import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { expect, it } from 'vitest'

import type { AuditEvent } from '../api/audit'
import type { User } from '../api/users'
import { apiError, startFakeBackend } from '../test/fakeBackend'
import { renderApp } from '../test/renderApp'

const rita: User = {
  id: 'user-1',
  username: 'rita',
  full_name: 'Rita Example',
  roles: ['quality_reviewer'],
  is_active: true,
  temporary_password_expires_at: null,
  created_at: '2026-12-30T10:00:00Z',
}
const USERS = '/api/v1/users'

function openUsers(users: User[] = [rita]) {
  const backend = startFakeBackend()
  backend.overrides.set(USERS, (_url, init) => {
    if (init?.method !== 'POST') return Response.json({ items: users, total: users.length })
    const user = {
      ...rita,
      ...(JSON.parse(String(init.body)) as Partial<User>),
      id: 'user-2',
      temporary_password_expires_at: '2027-01-02T10:00:00Z',
    }
    users.push(user)
    return Response.json({ user, temporary_password: 'shown-once' }, { status: 201 })
  })
  renderApp('/users')
  return backend
}

const type = (form: HTMLElement, label: string, value: string) =>
  fireEvent.change(within(form).getByLabelText(label), { target: { value } })
const role = (form: HTMLElement, name: RegExp) => within(form).getByRole('checkbox', { name })

it('lists every account with its roles and state', async () => {
  openUsers([
    rita,
    { ...rita, id: 'b', username: 'blocked', is_active: false },
    {
      ...rita,
      id: 'n',
      username: 'new',
      roles: ['inspector', 'administrator'],
      temporary_password_expires_at: '2027-01-02T10:00:00Z',
    },
  ])

  const table = await screen.findByRole('region', { name: 'Accounts' })
  const [, first, second, third] = within(table).getAllByRole('row')
  expect(first).toHaveTextContent('ritaRita ExampleQuality reviewerActive')
  expect(second).toHaveTextContent('Blocked')
  expect(third).toHaveTextContent('Inspector, Administrator')
  expect(third).toHaveTextContent('Temporary password until')
})

it('creates an account and shows its temporary password only once', async () => {
  const backend = openUsers()
  const form = await screen.findByRole('form', { name: 'New account' })
  const submit = () => fireEvent.click(within(form).getByRole('button', { name: 'Create account' }))

  type(form, 'User name', 'ines')
  type(form, 'Full name', 'Ines Example')
  submit()
  expect(within(form).getByRole('alert')).toHaveTextContent('choose at least one role')
  expect(backend.sent(USERS)).toEqual([])

  fireEvent.click(role(form, /^Inspector/))
  submit()
  expect(await screen.findByText('shown-once')).toBeInTheDocument()
  expect(backend.sent(USERS)).toEqual([
    { username: 'ines', full_name: 'Ines Example', roles: ['inspector'] },
  ])
  expect(await screen.findByRole('button', { name: 'ines' })).toBeInTheDocument()

  fireEvent.click(screen.getByRole('button', { name: 'Hide password' }))
  expect(await screen.findByRole('form', { name: 'New account' })).toBeInTheDocument()
  expect(screen.queryByText('shown-once')).not.toBeInTheDocument()
})

it.each([
  [apiError(409, 'username_taken', 'This user name already exists'), 'already exists'],
  [
    apiError(422, 'validation_error', 'Some values are missing or invalid', [
      { field: 'username', message: 'pattern' },
    ]),
    'The user name needs 3 to 50 lowercase letters',
  ],
])('explains why an account was not created', async (answer, message) => {
  const backend = openUsers()
  const form = await screen.findByRole('form', { name: 'New account' })
  backend.overrides.set(USERS, () => answer)
  type(form, 'User name', 'X')
  type(form, 'Full name', 'X')
  fireEvent.click(role(form, /^Inspector/))
  fireEvent.click(within(form).getByRole('button', { name: 'Create account' }))

  expect(await within(form).findByRole('alert')).toHaveTextContent(message)
  expect(within(form).getByLabelText('User name')).toHaveValue('X')
})

it('changes roles and blocks the login', async () => {
  const backend = openUsers()
  let sent: unknown
  backend.overrides.set(`${USERS}/user-1`, (_url, init) => {
    sent = [init?.method, JSON.parse(String(init?.body))]
    return Response.json({ ...rita, is_active: false })
  })
  fireEvent.click(await screen.findByRole('button', { name: 'rita' }))
  const form = screen.getByRole('form', { name: 'Change account' })

  expect(role(form, /^Quality reviewer/)).toBeChecked()
  fireEvent.click(role(form, /^Administrator/))
  fireEvent.click(within(form).getByRole('checkbox', { name: 'The person can log in' }))
  fireEvent.click(within(form).getByRole('button', { name: 'Save changes' }))

  expect(await screen.findByText('The account rita was changed.')).toBeInTheDocument()
  expect(sent).toEqual([
    'PATCH',
    {
      full_name: 'Rita Example',
      roles: ['quality_reviewer', 'administrator'],
      is_active: false,
    },
  ])
})

it('shows why a change was refused', async () => {
  const backend = openUsers()
  backend.overrides.set(`${USERS}/user-1`, () =>
    apiError(409, 'last_administrator', 'At least one active administrator must remain'),
  )
  fireEvent.click(await screen.findByRole('button', { name: 'rita' }))
  fireEvent.click(screen.getByRole('button', { name: 'Save changes' }))

  expect(await screen.findByRole('alert')).toHaveTextContent('administrator must remain')
})

it('asks before it interrupts another person', async () => {
  const backend = openUsers()
  const reset = `${USERS}/user-1/password-reset`
  const revoke = `${USERS}/user-1/session-revocation`
  backend.overrides.set(reset, () =>
    Response.json({ user: rita, temporary_password: 'new-secret' }),
  )
  backend.overrides.set(revoke, () => Response.json({ revoked: 2 }))
  fireEvent.click(await screen.findByRole('button', { name: 'rita' }))

  fireEvent.click(screen.getByRole('button', { name: 'Reset password' }))
  const question = screen.getByRole('group', { name: 'Reset password' })
  expect(question).toHaveTextContent('rita is logged out everywhere')
  expect(within(question).getByRole('button', { name: 'Reset password' })).toHaveFocus()
  fireEvent.click(within(question).getByRole('button', { name: 'Cancel' }))
  expect(backend.sent(reset)).toEqual([])

  fireEvent.click(screen.getByRole('button', { name: 'Reset password' }))
  fireEvent.click(screen.getByRole('button', { name: 'Reset password' }))
  expect(await screen.findByText('new-secret')).toBeInTheDocument()
  expect(backend.sent(reset)).toHaveLength(1)

  fireEvent.click(screen.getByRole('button', { name: 'End all sessions' }))
  fireEvent.click(screen.getByRole('button', { name: 'End all sessions' }))
  expect(await screen.findByText('Ended sessions: 2')).toBeInTheDocument()
})

// --- Audit log ---

const event: AuditEvent = {
  id: 9,
  created_at: '2026-12-30T10:00:00Z',
  action: 'user_changed',
  actor_username: 'admin',
  subject_id: 'user-1',
  ip_address: '127.0.0.1',
  details: { roles: { from: ['inspector'], to: [] }, username: 'rita', error_code: null },
}
const LOG = '/api/v1/audit-events'

it('shows who did what, in pages', async () => {
  const backend = startFakeBackend()
  backend.overrides.set(LOG, (url) =>
    Response.json(
      url.searchParams.get('before') === '9'
        ? {
            items: [{ ...event, id: 8, action: 'login_failed', actor_username: null, details: {} }],
            next_before: null,
          }
        : { items: [event], next_before: 9 },
    ),
  )
  renderApp('/audit-log')

  const table = await screen.findByRole('region', { name: 'Audit log' })
  const [, row] = within(table).getAllByRole('row')
  for (const text of ['admin', 'Account changed', '127.0.0.1', 'roles: inspector → none', 'rita']) {
    expect(row).toHaveTextContent(text)
  }
  expect(row).not.toHaveTextContent('error code')

  fireEvent.click(screen.getByRole('button', { name: 'Show older entries' }))
  expect(await within(table).findByText('Unknown or system')).toBeInTheDocument()
  expect(within(table).getAllByRole('row')).toHaveLength(3)
  expect(screen.queryByRole('button', { name: 'Show older entries' })).not.toBeInTheDocument()
})

it('filters the log by action and person', async () => {
  const backend = startFakeBackend()
  backend.overrides.set(LOG, () => Response.json({ items: [], next_before: null }))
  renderApp('/audit-log')
  const form = await screen.findByRole('form', { name: 'Filter the audit log' })

  type(form, 'Action', 'login')
  type(form, 'User name', ' rita ')
  fireEvent.click(within(form).getByRole('button', { name: 'Search' }))

  expect(await screen.findByText('No entries match these filters')).toBeInTheDocument()
  await waitFor(() =>
    expect(backend.requests(LOG).at(-1)?.search).toBe('?action=login&username=rita'),
  )
})
