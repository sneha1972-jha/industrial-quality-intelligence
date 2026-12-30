import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { expect, it, vi } from 'vitest'

import { apiError, makeAccount, makeInspection, startFakeBackend } from '../test/fakeBackend'
import { renderApp } from '../test/renderApp'

const LOGIN = '/api/v1/auth/login'
const PASSWORD = '/api/v1/auth/password'
const inspection = makeInspection(1)

function loggedOut() {
  const backend = startFakeBackend([inspection])
  backend.session.account = null
  backend.overrides.set(LOGIN, () => {
    backend.session.account = makeAccount()
    return Response.json(backend.session.account)
  })
  return backend
}

const type = (label: string, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } })

async function logIn() {
  await screen.findByRole('form', { name: 'Log in' })
  type('User name', 'test.person')
  type('Password', 'a private phrase')
  fireEvent.click(screen.getByRole('button', { name: 'Log in' }))
}

it('asks for a login first and then opens the wanted address', async () => {
  const backend = loggedOut()
  const router = renderApp(`/inspections/${inspection.id}`)

  expect(await screen.findByRole('heading', { name: 'Log in' })).toBeInTheDocument()
  expect(screen.queryByRole('navigation')).not.toBeInTheDocument()
  expect(backend.requests(`/api/v1/inspections/${inspection.id}`)).toEqual([])
  await logIn()

  expect(await screen.findByText(inspection.id)).toBeInTheDocument()
  expect(router.state.location.pathname).toBe(`/inspections/${inspection.id}`)
  expect(backend.sent(LOGIN)).toEqual([{ username: 'test.person', password: 'a private phrase' }])
})

it('sends the session cookie, but never reads it', async () => {
  startFakeBackend([inspection])
  renderApp('/')
  await screen.findByRole('link', { name: 'Test Person' })

  const { calls } = vi.mocked(fetch).mock
  expect(calls.length).toBeGreaterThan(3)
  for (const [, init] of calls) expect(init?.credentials).toBe('include')
})

it('explains a refused login and clears only the password', async () => {
  const backend = loggedOut()
  backend.overrides.set(LOGIN, () =>
    apiError(401, 'invalid_credentials', 'The user name or password is wrong'),
  )
  renderApp('/')
  await logIn()

  expect(await screen.findByRole('alert')).toHaveTextContent('The user name or password is wrong')
  expect(screen.getByLabelText('Password')).toHaveValue('')
  expect(screen.getByLabelText('User name')).toHaveValue('test.person')
})

it('does not send an incomplete login', async () => {
  const backend = loggedOut()
  renderApp('/')
  fireEvent.click(await screen.findByRole('button', { name: 'Log in' }))

  expect(screen.getByRole('alert')).toHaveTextContent('Enter your user name and password.')
  expect(backend.sent(LOGIN)).toEqual([])
})

it('shows the login again as soon as the session has ended', async () => {
  const backend = startFakeBackend([inspection])
  renderApp('/')
  await screen.findByRole('link', { name: 'Test Person' })

  const ended = () => apiError(401, 'not_authenticated', 'Log in to continue')
  backend.overrides.set('/api/v1/inspections', ended)
  fireEvent.click(screen.getByRole('link', { name: 'Inspections' }))

  expect(await screen.findByRole('form', { name: 'Log in' })).toBeInTheDocument()
  expect(screen.queryByText('Test Person')).not.toBeInTheDocument()
})

it('forgets all loaded data at the logout', async () => {
  const backend = startFakeBackend([inspection])
  backend.overrides.set('/api/v1/auth/logout', () => new Response(null, { status: 204 }))
  // Data stays fresh, so only a real removal leads to a new request.
  const router = renderApp('/inspections', { staleTime: Infinity })
  await screen.findByText('1 inspection found')

  fireEvent.click(screen.getByRole('button', { name: 'Log out' }))
  await screen.findByRole('form', { name: 'Log in' })
  expect(router.state.location.pathname).toBe('/')

  backend.inspections.length = 0
  backend.overrides.set(LOGIN, () => Response.json(makeAccount({ full_name: 'Next Person' })))
  await logIn()
  expect(await screen.findByRole('link', { name: 'Next Person' })).toBeInTheDocument()
  expect(await screen.findByText('No inspections yet')).toBeInTheDocument()
})

it('says so if the logout did not work', async () => {
  const backend = startFakeBackend()
  backend.overrides.set('/api/v1/auth/logout', () => apiError(500, 'internal_error', 'Broken'))
  renderApp('/')
  fireEvent.click(await screen.findByRole('button', { name: 'Log out' }))

  expect(await screen.findByText('You are still logged in. Broken')).toBeInTheDocument()
})

it('does not show the login while the backend is unreachable', async () => {
  const backend = startFakeBackend()
  backend.session.account = null
  backend.overrides.set('/api/v1/auth/me', () => {
    throw new TypeError('Failed to fetch')
  })
  renderApp('/')

  expect(await screen.findByText('The login could not be checked')).toBeInTheDocument()
  expect(screen.queryByRole('form')).not.toBeInTheDocument()
  // A person with a valid session continues without a new login.
  backend.overrides.clear()
  backend.session.account = makeAccount()
  fireEvent.click(screen.getByRole('button', { name: /Try/ }))
  expect(await screen.findByRole('link', { name: 'Test Person' })).toBeInTheDocument()
})

it('requires an own password after a temporary one', async () => {
  const backend = startFakeBackend()
  backend.session.account = makeAccount({ must_change_password: true })
  backend.overrides.set(PASSWORD, () => {
    backend.session.account = makeAccount()
    return Response.json(backend.session.account)
  })
  renderApp('/users')

  await screen.findByRole('heading', { name: 'Choose your own password' })
  expect(screen.queryByRole('navigation')).not.toBeInTheDocument()
  type('Current password', 'temporary')
  type('New password', 'my own long phrase')
  type('Repeat new password', 'my own lung phrase')
  fireEvent.click(screen.getByRole('button', { name: 'Change password' }))
  expect(screen.getByRole('alert')).toHaveTextContent('The new passwords are different.')
  expect(backend.sent(PASSWORD)).toEqual([])

  type('Repeat new password', 'my own long phrase')
  fireEvent.click(screen.getByRole('button', { name: 'Change password' }))
  expect(await screen.findByRole('link', { name: 'Test Person' })).toBeInTheDocument()
  expect(backend.sent(PASSWORD)).toEqual([
    { current_password: 'temporary', new_password: 'my own long phrase' },
  ])
})

it('shows each person only the pages of their roles', async () => {
  const backend = startFakeBackend([inspection])
  backend.session.account = makeAccount({
    roles: ['quality_manager'],
    permissions: ['inspection:read', 'review:read', 'report:create'],
  })
  renderApp('/users')

  expect(await screen.findByText('Your account cannot open this page')).toBeInTheDocument()
  const links = within(screen.getByRole('navigation', { name: 'Main' })).getAllByRole('link')
  expect(links.map((link) => link.textContent)).toEqual(['Dashboard', 'Inspections'])
  expect(backend.requests('/api/v1/users')).toEqual([])

  fireEvent.click(screen.getByRole('link', { name: 'Inspections' }))
  await screen.findByText('1 inspection found')
  expect(screen.queryByRole('link', { name: 'New inspection' })).not.toBeInTheDocument()
})

it('starts administrators without another role with the accounts', async () => {
  const backend = startFakeBackend()
  backend.session.account = makeAccount({ permissions: ['user:manage', 'audit:read'] })
  const router = renderApp('/')

  await waitFor(() => expect(router.state.location.pathname).toBe('/users'))
  expect(backend.requests('/api/v1/inspections')).toEqual([])
})
