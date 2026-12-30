import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { expect, it } from 'vitest'

import { apiError, makeInspection, startFakeBackend } from '../test/fakeBackend'
import { renderApp } from '../test/renderApp'

const panel = (name: string) => screen.getByRole('region', { name })

it('shows the real total, breakdowns and newest inspections', async () => {
  startFakeBackend([
    ...Array.from({ length: 6 }, (_, index) => makeInspection(index + 1)),
    makeInspection(7, { target: 'casting', stage: 'incoming', status: 'failed' }),
  ])
  renderApp('/')

  expect(screen.getByRole('heading', { level: 1, name: 'Dashboard' })).toBeInTheDocument()
  await waitFor(() => expect(panel('Total inspections')).toHaveTextContent('7'))

  const breakdown = panel('Inspection breakdown')
  const count = async (label: string) =>
    (await within(breakdown).findByRole('link', { name: label })).parentElement?.textContent
  expect(await count('Pending')).toBe('Pending6')
  expect(await count('Failed')).toBe('Failed1')
  expect(await count('Completed')).toBe('Completed0')
  expect(await count('Weld')).toBe('Weld6')
  expect(await count('Casting')).toBe('Casting1')
  expect(await count('Final')).toBe('Final6')
  expect(within(breakdown).getByRole('link', { name: 'Weld' })).toHaveAttribute(
    'href',
    '/inspections?target=weld',
  )

  const table = screen.getByRole('table')
  expect(within(table).getAllByRole('row')).toHaveLength(1 + 5)
  expect(within(table).getByRole('link', { name: '0001aaaa' })).toBeInTheDocument()
})

it('shows the progress of the analyses and what people still have to review', async () => {
  startFakeBackend([
    makeInspection(1, { status: 'processing' }),
    makeInspection(2, { status: 'completed' }),
    makeInspection(3, { status: 'completed' }),
    makeInspection(4, { status: 'completed', review_status: 'rejected' }),
  ])
  renderApp('/')

  const breakdown = panel('Inspection breakdown')
  const awaiting = await within(breakdown).findByRole('link', { name: 'Awaiting review' })
  expect(awaiting.parentElement).toHaveTextContent('Awaiting review2')
  expect(awaiting).toHaveAttribute(
    'href',
    '/inspections?status=completed&review_status=not_reviewed',
  )
  const text = (name: string) =>
    within(breakdown).getByRole('link', { name }).parentElement?.textContent
  expect(text('Processing')).toBe('Processing1')
  expect(text('Completed')).toBe('Completed3')
  expect(text('Rejected by a person')).toBe('Rejected by a person1')
})

it('says when the AI service only invents results', async () => {
  startFakeBackend()
  renderApp('/')

  expect(
    await within(panel('System status')).findByText('Mock mode: results are invented for testing'),
  ).toBeInTheDocument()
})

it('names the trained model and calls it experimental', async () => {
  const backend = startFakeBackend()
  backend.overrides.set('/health/inference', () =>
    Response.json({
      status: 'ready',
      model_kind: 'model',
      model_name: 'gc10-resnet50-1333',
      model_version: '1.0.0',
    }),
  )
  renderApp('/')

  expect(
    await within(panel('System status')).findByText(
      'Experimental model: gc10-resnet50-1333, version 1.0.0',
    ),
  ).toBeInTheDocument()
})

it.each([
  ['inference_unavailable', 'AI service unavailable'],
  ['model_unavailable', 'No AI model'],
  ['internal_error', 'AI service status unknown'],
])('explains the AI service problem %s', async (code, title) => {
  const backend = startFakeBackend()
  backend.overrides.set('/health/inference', () => apiError(503, code, 'Not available'))
  renderApp('/')

  expect(await within(panel('System status')).findByText(title)).toBeInTheDocument()
})

it('offers the first inspection when there are none', async () => {
  startFakeBackend([])
  renderApp('/')

  const recent = panel('Recent inspections')
  expect(within(recent).getByRole('status')).toHaveTextContent('Loading recent inspections')
  expect(await within(recent).findByText('No inspections yet')).toBeInTheDocument()
  expect(panel('Total inspections')).toHaveTextContent('0')
})

it('shows whether the backend and the database are ready', async () => {
  startFakeBackend()
  renderApp('/')

  const status = panel('System status')
  expect(await within(status).findByText('Backend connected')).toBeInTheDocument()
  expect(await within(status).findByText('Database ready')).toBeInTheDocument()
})

it('shows no numbers when the database is unavailable, and recovers', async () => {
  const backend = startFakeBackend([makeInspection(1)])
  const unavailable = () => apiError(503, 'database_unavailable', 'The database is not available')
  backend.overrides.set('/health/ready', unavailable)
  backend.overrides.set('/api/v1/inspections', unavailable)
  renderApp('/')

  const status = panel('System status')
  expect(await within(status).findByText('Database unavailable')).toBeInTheDocument()
  expect(await within(status).findByText('Backend connected')).toBeInTheDocument()
  const recent = panel('Recent inspections')
  expect(await within(recent).findByRole('alert')).toHaveTextContent('PostgreSQL is running')
  expect(panel('Total inspections')).toHaveTextContent('Not available')
  expect(panel('Total inspections')).not.toHaveTextContent(/\d/)

  backend.overrides.clear()
  fireEvent.click(within(recent).getByRole('button', { name: 'Try again' }))

  expect(await within(recent).findByRole('table')).toBeInTheDocument()
  expect(panel('Total inspections')).toHaveTextContent('1')
})

it('does not blame the database when the backend itself is unreachable', async () => {
  const backend = startFakeBackend()
  const fail = () => Promise.reject(new TypeError('Failed to fetch'))
  backend.overrides.set('/health', fail)
  backend.overrides.set('/health/ready', fail)
  renderApp('/')

  const status = panel('System status')
  expect(await within(status).findByText('Backend unavailable')).toBeInTheDocument()
  expect(await within(status).findByText('Database status unknown')).toBeInTheDocument()
})

it('opens the list and the form', async () => {
  startFakeBackend()
  const router = renderApp('/')

  fireEvent.click(screen.getByRole('link', { name: 'Inspections' }))
  expect(await screen.findByRole('heading', { name: 'Inspections' })).toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'Inspections' })).toHaveAttribute('aria-current', 'page')
  expect(screen.getByRole('main')).toHaveFocus()
  expect(document.title).toBe('Inspections | IQIP')

  fireEvent.click(screen.getByRole('link', { name: 'New inspection' }))
  expect(await screen.findByRole('form', { name: 'New inspection' })).toBeInTheDocument()
  expect(router.state.location.pathname).toBe('/inspections/new')
})

it('explains an unknown address', () => {
  startFakeBackend()
  renderApp('/unknown')

  expect(screen.getByRole('heading', { name: 'Page not found' })).toBeInTheDocument()
})
