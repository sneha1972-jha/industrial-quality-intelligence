import { act, fireEvent, screen, waitFor, within } from '@testing-library/react'
import { expect, it } from 'vitest'

import { apiError, makeInspection, startFakeBackend } from '../test/fakeBackend'
import { renderApp } from '../test/renderApp'

const LIST = '/api/v1/inspections'
const many = (count: number) =>
  Array.from({ length: count }, (_, index) => makeInspection(index + 1))
const select = (label: string, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } })

it('lists every property of an inspection and opens its page', async () => {
  const { inspections } = startFakeBackend([
    makeInspection(1, { target: 'steel_surface', stage: 'in_process', status: 'processing' }),
    makeInspection(2, { imaging_method: 'radiographic', batch_reference: null }),
  ])
  const router = renderApp('/inspections')

  expect(screen.getByRole('status')).toHaveTextContent('Loading inspections')
  const [, first, second] = await screen.findAllByRole('row')
  for (const text of [
    '0001aaaa',
    'Steel surface',
    'Visual',
    'In-process',
    'HEAT-1',
    'Processing',
  ]) {
    expect(first).toHaveTextContent(text)
  }
  expect(first).toHaveTextContent('2026')
  expect(second).toHaveTextContent('Radiographic')
  expect(second).toHaveTextContent('None')

  fireEvent.click(screen.getByRole('link', { name: '0001aaaa' }))
  await waitFor(() =>
    expect(router.state.location.pathname).toBe(`/inspections/${inspections[0]?.id}`),
  )
})

it('sends every filter to the backend and can clear them', async () => {
  const backend = startFakeBackend([
    makeInspection(1),
    makeInspection(2, { target: 'casting', imaging_method: 'radiographic', stage: 'incoming' }),
  ])
  const router = renderApp('/inspections')
  await screen.findByText('2 inspections found')

  select('Target', 'casting')
  select('Imaging method', 'radiographic')
  select('Stage', 'incoming')
  select('Status', 'pending')
  fireEvent.change(screen.getByLabelText('Batch reference'), { target: { value: ' HEAT-2 ' } })
  fireEvent.submit(screen.getByRole('search'))

  expect(await screen.findByText('1 inspection found')).toBeInTheDocument()
  expect(screen.getByRole('link', { name: '0002aaaa' })).toBeInTheDocument()
  expect(screen.queryByRole('link', { name: '0001aaaa' })).not.toBeInTheDocument()
  expect(Object.fromEntries(backend.requests(LIST).at(-1)!.searchParams)).toEqual({
    target: 'casting',
    imaging_method: 'radiographic',
    stage: 'incoming',
    status: 'pending',
    batch_reference: 'HEAT-2',
    limit: '20',
    offset: '0',
  })

  fireEvent.click(screen.getByRole('button', { name: 'Clear filters' }))
  expect(await screen.findByText('2 inspections found')).toBeInTheDocument()
  expect(router.state.location.search).toBe('')
  expect(screen.getByLabelText('Batch reference')).toHaveValue('')
})

it('restores filters and page from the address', async () => {
  const backend = startFakeBackend(many(45))
  renderApp('/inspections?target=weld&batch_reference=&stage=nonsense&page=3')

  expect(await screen.findByText('Page 3 of 3')).toBeInTheDocument()
  expect(screen.getByLabelText('Target')).toHaveValue('weld')
  expect(screen.getByLabelText('Stage')).toHaveValue('')
  expect(backend.requests(LIST)[0]?.search).toBe('?target=weld&limit=20&offset=40')
})

it('moves between pages and returns to the first page after a filter change', async () => {
  startFakeBackend(many(45))
  const router = renderApp('/inspections')
  expect(await screen.findByText('Showing 1–20 of 45')).toBeInTheDocument()
  const previous = screen.getByRole('button', { name: 'Previous' })
  const next = screen.getByRole('button', { name: 'Next' })
  expect(previous).toHaveAttribute('aria-disabled', 'true')

  fireEvent.click(next)
  expect(await screen.findByText('Showing 21–40 of 45')).toBeInTheDocument()
  expect(await screen.findByRole('link', { name: '0021aaaa' })).toBeInTheDocument()
  fireEvent.click(next)
  expect(await screen.findByText('Showing 41–45 of 45')).toBeInTheDocument()
  expect(next).toHaveAttribute('aria-disabled', 'true')
  fireEvent.click(next)
  expect(router.state.location.search).toBe('?page=3')

  await act(() => router.navigate(-1))
  expect(await screen.findByText('Page 2 of 3')).toBeInTheDocument()

  select('Status', 'pending')
  expect(await screen.findByText('Page 1 of 3')).toBeInTheDocument()
  expect(router.state.location.search).toBe('?status=pending')
})

it('explains a page beyond the last one', async () => {
  startFakeBackend(many(3))
  renderApp('/inspections?page=9')

  expect(await screen.findByText('This page does not exist')).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Go to the first page' }))
  expect(await screen.findByText('3 inspections found')).toBeInTheDocument()
})

it('distinguishes an empty database from filters without a match', async () => {
  startFakeBackend([])
  renderApp('/inspections')
  expect(await screen.findByText('No inspections yet')).toBeInTheDocument()

  select('Target', 'weld')
  expect(await screen.findByText('No inspections match these filters')).toBeInTheDocument()
})

it('does not search for an impossible batch reference', async () => {
  const backend = startFakeBackend([makeInspection(1)])
  renderApp('/inspections')
  await screen.findByText('1 inspection found')
  const input = screen.getByLabelText('Batch reference')

  fireEvent.change(input, { target: { value: 'x'.repeat(101) } })
  fireEvent.submit(screen.getByRole('search'))

  expect(input).toHaveAccessibleDescription('Use at most 100 characters.')
  expect(input).toBeInvalid()
  expect(backend.requests(LIST)).toHaveLength(1)
})

it('explains a failure and recovers when the user tries again', async () => {
  const backend = startFakeBackend([makeInspection(1)])
  backend.overrides.set(LIST, () => new Response('<h1>Bad gateway</h1>', { status: 502 }))
  renderApp('/inspections')

  expect(await screen.findByRole('alert')).toHaveTextContent('reported an error (502)')
  // One automatic repetition, then the user decides.
  expect(backend.requests(LIST)).toHaveLength(2)

  let answer = (_response: Response) => {}
  backend.overrides.set(LIST, () => new Promise((resolve) => (answer = resolve)))
  const button = screen.getByRole('button', { name: 'Try again' })
  button.focus()
  fireEvent.click(button)
  expect(await screen.findByRole('button', { name: 'Trying again…' })).toHaveFocus()
  expect(screen.getByRole('alert')).toBeInTheDocument()

  answer(Response.json({ items: backend.inspections, total: 1, limit: 20, offset: 0 }))
  expect(await screen.findByRole('table')).toBeInTheDocument()
})

it('refuses data that does not match the documented format', async () => {
  const backend = startFakeBackend()
  backend.overrides.set(LIST, () =>
    Response.json({ items: [{ id: 'x' }], total: 1, limit: 20, offset: 0 }),
  )
  renderApp('/inspections')

  expect(await screen.findByRole('alert')).toHaveTextContent('unexpected response')
})

it('does not repeat a request that the backend refused', async () => {
  const backend = startFakeBackend()
  backend.overrides.set(LIST, () => apiError(400, 'host_not_allowed', 'This host is not allowed'))
  renderApp('/inspections')

  const alert = await screen.findByRole('alert')
  expect(within(alert).getByText('This host is not allowed')).toBeInTheDocument()
  expect(backend.requests(LIST)).toHaveLength(1)
})

it('filters by the decision of a person', async () => {
  const backend = startFakeBackend([
    makeInspection(1, { status: 'completed' }),
    makeInspection(2, { status: 'completed', review_status: 'needs_follow_up' }),
  ])
  renderApp('/inspections')
  await screen.findByText('2 inspections found')

  select('Human review', 'needs_follow_up')

  expect(await screen.findByText('1 inspection found')).toBeInTheDocument()
  expect(screen.getByRole('row', { name: /0002aaaa/ })).toHaveTextContent('Needs follow-up')
  expect(backend.requests(LIST).at(-1)?.searchParams.get('review_status')).toBe('needs_follow_up')
})
