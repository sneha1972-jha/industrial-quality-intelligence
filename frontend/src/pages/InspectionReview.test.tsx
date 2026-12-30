import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { expect, it } from 'vitest'

import type { Review } from '../api/reviews'
import {
  apiError,
  makeAccount,
  makeAnalysis,
  makeInspection,
  startFakeBackend,
} from '../test/fakeBackend'
import { renderApp } from '../test/renderApp'

const inspection = makeInspection(1, { target: 'steel_surface', status: 'completed' })
const path = `/api/v1/inspections/${inspection.id}/reviews`

const saved: Review = {
  id: 'review-1',
  analysis_id: 'analysis-1',
  reviewer: 'Test Person',
  reviewer_username: 'test.person',
  decision: 'needs_follow_up',
  notes: 'Measure again.',
  created_at: '2026-12-28T11:00:00Z',
  findings: [
    { detection_id: 'detection-1', verdict: 'confirmed' },
    { detection_id: 'detection-2', verdict: 'flagged' },
  ],
}

async function open(reviews: Review[] = []) {
  const backend = startFakeBackend([inspection])
  backend.analyses.set(inspection.id, {
    supported: true,
    can_start: true,
    items: [makeAnalysis(inspection)],
  })
  backend.reviews.set(inspection.id, reviews)
  renderApp(`/inspections/${inspection.id}`)
  return { backend, form: await screen.findByRole('form', { name: 'Human review' }) }
}

function choose(form: HTMLElement, group: string | RegExp, answer: string) {
  const question = within(form).getByRole('group', { name: group })
  fireEvent.click(within(question).getByRole('radio', { name: answer }))
}

const save = () => fireEvent.click(screen.getByRole('button', { name: 'Save review' }))

it('saves a verdict for every finding and the overall decision', async () => {
  const { backend, form } = await open()
  backend.overrides.set(path, (_url, init) => {
    if (init?.method === 'POST') {
      backend.reviews.set(inspection.id, [saved])
      return Response.json(saved, { status: 201 })
    }
    return Response.json({ items: backend.reviews.get(inspection.id) })
  })

  choose(form, /Finding 1/, 'Accept')
  choose(form, /Finding 2/, 'Flag')
  choose(form, 'Overall decision', 'Needs follow-up')
  fireEvent.change(within(form).getByLabelText('Notes (optional)'), {
    target: { value: 'Measure again.' },
  })
  save()

  expect(await screen.findByText('The review was saved.')).toBeInTheDocument()
  expect(backend.sent(path)).toEqual([
    {
      request_id: expect.stringMatching(/^[0-9a-f-]{36}$/),
      analysis_id: 'analysis-1',
      decision: 'needs_follow_up',
      notes: 'Measure again.',
      findings: saved.findings,
    },
  ])
  expect(await screen.findByText('Findings: 1 accepted, 1 flagged')).toBeInTheDocument()
  // The answers are cleared, so that they are not sent again by accident.
  for (const option of within(form).getAllByRole('radio')) expect(option).not.toBeChecked()
})

it('never decides for the person and names what is missing', async () => {
  const { backend, form } = await open()
  for (const option of within(form).getAllByRole('radio')) expect(option).not.toBeChecked()

  save()

  const alert = within(form).getByRole('alert')
  expect(alert).toHaveTextContent('Accept, reject or flag every finding.')
  expect(alert).toHaveTextContent('Choose an overall decision.')
  expect(backend.sent(path)).toEqual([])
})

it('accepts all findings at once, but not the part', async () => {
  const { form } = await open()

  fireEvent.click(within(form).getByRole('button', { name: 'Accept all findings' }))

  for (const option of within(form).getAllByRole('radio', { name: 'Accept' })) {
    expect(option).toBeChecked()
  }
  expect(within(form).getByRole('radio', { name: 'Accept part' })).not.toBeChecked()
})

it('keeps the answers after a failure and sends the same request again', async () => {
  const { backend, form } = await open()
  let attempts = 0
  backend.overrides.set(path, (_url, init) => {
    if (init?.method !== 'POST') return Response.json({ items: [] })
    attempts += 1
    return attempts === 1
      ? apiError(503, 'database_unavailable', 'The database is unavailable')
      : Response.json(saved, { status: 201 })
  })
  fireEvent.click(within(form).getByRole('button', { name: 'Accept all findings' }))
  choose(form, 'Overall decision', 'Reject part')

  save()
  expect(await within(form).findByRole('alert')).toHaveTextContent('The review was not saved')
  expect(within(form).getByRole('radio', { name: 'Reject part' })).toBeChecked()
  save()

  await waitFor(() => expect(backend.sent(path)).toHaveLength(2))
  const [first, second] = backend.sent(path)
  expect(second).toEqual(first)
})

it('shows the history with what each decision was based on', async () => {
  await open([
    saved,
    {
      ...saved,
      id: 'review-0',
      analysis_id: null,
      reviewer: 'Old Name',
      reviewer_username: null,
      decision: 'rejected',
      notes: null,
      findings: [],
    },
  ])

  const history = await screen.findByText('Measure again.')
  expect(history.closest('li')).toHaveTextContent('Based on a test result, not a trained model')
  expect(history.closest('li')).toHaveTextContent('Test Person (test.person)')
  const old = screen.getByText('Part rejected').closest('li')
  expect(old).toHaveTextContent('Without an AI result')
  expect(old).toHaveTextContent('Old Name (typed name, not verified)')
})

it('uses the account as the reviewer and offers no field for a name', async () => {
  const { form } = await open()

  expect(form).toHaveTextContent('saved under your name: Test Person (test.person)')
  expect(within(form).getAllByRole('textbox')).toHaveLength(1) // the notes
})

it('lets only reviewers decide and only allowed people start an analysis', async () => {
  const backend = startFakeBackend([{ ...inspection, status: 'pending' }])
  backend.session.account = makeAccount({ permissions: ['inspection:read', 'review:read'] })
  renderApp(`/inspections/${inspection.id}`)

  expect(await screen.findByText('This image has not been analysed yet.')).toBeInTheDocument()
  expect(screen.getByText('Only quality reviewers can record a decision.')).toBeInTheDocument()
  expect(screen.queryByRole('form')).not.toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Start analysis' })).not.toBeInTheDocument()
  expect(screen.queryByRole('link', { name: 'Report' })).not.toBeInTheDocument()
})
