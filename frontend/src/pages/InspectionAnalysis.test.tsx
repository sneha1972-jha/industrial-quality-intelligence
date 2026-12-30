import { fireEvent, screen, waitFor, within } from '@testing-library/react'
import { expect, it, vi } from 'vitest'

import type { AnalysisList } from '../api/analyses'
import {
  apiError,
  makeAnalysis,
  makeDetection,
  makeInspection,
  startFakeBackend,
} from '../test/fakeBackend'
import { renderApp } from '../test/renderApp'

const inspection = makeInspection(1, { target: 'steel_surface', status: 'completed' })
const path = `/api/v1/inspections/${inspection.id}`
const running = {
  id: 'analysis-1',
  image_id: inspection.images[0]?.id ?? '',
  status: 'running',
  created_at: '2026-12-28T10:00:00Z',
} as const

function open(list?: Partial<AnalysisList>) {
  const backend = startFakeBackend([inspection])
  if (list) {
    backend.analyses.set(inspection.id, { supported: true, can_start: true, items: [], ...list })
  }
  renderApp(`/inspections/${inspection.id}`)
  return backend
}

/** jsdom does not load images, so this reports the size that a browser would find. */
async function loadImage(width = 1200, height = 800) {
  const image = await screen.findByRole('img', { name: /Original file/ })
  Object.defineProperties(image, {
    naturalWidth: { value: width },
    naturalHeight: { value: height },
  })
  fireEvent.load(image)
  return image
}

it('starts an analysis and shows its result without a reload', async () => {
  const backend = open()
  backend.overrides.set(`${path}/analyses`, (_url, init) => {
    if (init?.method !== 'POST')
      return Response.json({ supported: true, can_start: true, items: [] })
    backend.overrides.delete(`${path}/analyses`)
    backend.analyses.set(inspection.id, { supported: true, can_start: false, items: [running] })
    return Response.json(running, { status: 202 })
  })

  fireEvent.click(await screen.findByRole('button', { name: 'Start analysis' }))

  await screen.findByText(/The image is being analysed/)
  expect(screen.queryByRole('form', { name: 'Human review' })).not.toBeInTheDocument()
  expect(backend.sent(`${path}/analyses`)).toEqual([{ replaces_analysis_id: null }])

  backend.analyses.set(inspection.id, {
    supported: true,
    can_start: true,
    items: [makeAnalysis(inspection)],
  })
  expect(
    await screen.findByText('2 possible defects', undefined, { timeout: 4000 }),
  ).toBeInTheDocument()
})

it('explains why an analysis could not be started', async () => {
  const backend = open()
  await screen.findByRole('button', { name: 'Start analysis' })
  backend.overrides.set(`${path}/analyses`, (_url, init) =>
    init?.method === 'POST'
      ? apiError(409, 'analysis_running', 'The inspection is already being analysed')
      : Response.json({ supported: true, can_start: false, items: [running] }),
  )

  fireEvent.click(screen.getByRole('button', { name: 'Start analysis' }))

  expect(await screen.findByText(/already being analysed/)).toBeInTheDocument()
  // The page also shows what somebody else has started.
  expect(await screen.findByText(/The image is being analysed/)).toBeInTheDocument()
})

it.each([
  ['inference_unreachable', /cannot be reached/],
  ['inference_timeout', /took too long/],
  ['model_unavailable', /no usable model/],
  ['something_new', /unexpected problem/],
])('explains the failure %s and offers another attempt', async (error_code, message) => {
  open({
    items: [{ ...running, status: 'failed', finished_at: '2026-12-28T10:01:00Z', error_code }],
  })

  expect(await screen.findByRole('alert')).toHaveTextContent(message)
  expect(screen.getByRole('button', { name: 'Try again' })).toBeInTheDocument()
})

it('draws every finding at its place on the original image', async () => {
  open({ items: [makeAnalysis(inspection)] })
  await screen.findByText('2 possible defects')
  expect(screen.queryByRole('group', { name: 'Findings on the image' })).not.toBeInTheDocument()

  await loadImage()

  const overlay = screen.getByRole('group', { name: 'Findings on the image' })
  const first = within(overlay).getByRole('button', { name: 'Finding 1: Weld line, score 0.89' })
  const second = within(overlay).getByRole('button', { name: 'Finding 2: Inclusion, score 0.88' })
  expect(first).toHaveStyle({ left: '10%', top: '10%', width: '20%', height: '50%' })
  expect(second).toHaveStyle({ left: '75%', top: '0%', width: '25%', height: '25%' })

  fireEvent.click(screen.getByRole('checkbox', { name: 'Show findings on the image' }))
  expect(overlay).not.toBeInTheDocument()
})

it('uses the upright size for a turned phone photo', async () => {
  open({ items: [makeAnalysis(inspection, { image_width: 800, image_height: 1200 })] })
  await screen.findByText('2 possible defects')

  await loadImage(800, 1200)

  expect(screen.getByRole('group', { name: 'Findings on the image' })).toBeInTheDocument()
})

it('does not draw findings on an image of another size', async () => {
  open({ items: [makeAnalysis(inspection)] })
  await screen.findByText('2 possible defects')

  await loadImage(800, 1200)

  expect(screen.getByRole('alert')).toHaveTextContent('The findings cannot be drawn')
  expect(screen.queryByRole('group', { name: 'Findings on the image' })).not.toBeInTheDocument()
})

it('shows one finding in detail, selected on the image or in the list', async () => {
  open({ items: [makeAnalysis(inspection)] })
  await screen.findByText('2 possible defects')
  await loadImage()
  const name = 'Finding 2: Inclusion, score 0.88'

  const [onImage] = screen.getAllByRole('button', { name })
  if (onImage) fireEvent.click(onImage)

  for (const button of screen.getAllByRole('button', { name })) {
    expect(button).toHaveAttribute('aria-pressed', 'true')
  }
  const details = screen.getByRole('region', { name: 'Details of finding 2' })
  expect(details).toHaveTextContent('7_yiwu (ID 8)')
  expect(details).toHaveTextContent('300 × 200 px')
  expect(details).toHaveTextContent('Confidence score0.88')
  expect(details).not.toHaveTextContent('%')
})

it('shows the evidence of every finding at once and selects the first one', async () => {
  open({ items: [makeAnalysis(inspection)] })
  await screen.findByText('2 possible defects')
  await loadImage()

  for (const button of screen.getAllByRole('button', { name: /^Finding 1/ })) {
    expect(button).toHaveAttribute('aria-pressed', 'true')
  }
  for (const button of screen.getAllByRole('button', { name: /^Finding 2/ })) {
    expect(button).toHaveAttribute('aria-pressed', 'false')
  }
  const first = screen.getByRole('region', { name: 'Details of finding 1' })
  expect(within(first).getByRole('img', { name: 'Enlarged area of finding 1' })).toBeVisible()
  expect(first).toHaveTextContent('x 120 to 360, y 80 to 480 px')
  expect(screen.getByRole('img', { name: 'Enlarged area of finding 2' })).toBeVisible()
  expect(screen.getByText(/It is not a probability/)).toBeInTheDocument()
})

it('selects the first finding of a new result again', async () => {
  const backend = open({ items: [makeAnalysis(inspection)] })
  await screen.findByText('2 possible defects')
  fireEvent.click(screen.getByRole('button', { name: /^Finding 2/ }))
  backend.analyses.set(inspection.id, {
    supported: true,
    can_start: true,
    items: [
      makeAnalysis(inspection, { id: 'analysis-2', detections: [makeDetection(1, { id: 'new' })] }),
    ],
  })
  fireEvent.click(screen.getByRole('button', { name: 'Replace test result' }))

  await screen.findByText('1 possible defect')
  expect(screen.getByRole('button', { name: /^Finding 1/ })).toHaveAttribute('aria-pressed', 'true')
})

it('shows no enlarged area if the image has another size', async () => {
  open({ items: [makeAnalysis(inspection, { detections: [makeDetection(1)] })] })
  const crop = await screen.findByRole('img', { name: 'Enlarged area of finding 1' })
  Object.defineProperties(crop, { naturalWidth: { value: 5 }, naturalHeight: { value: 5 } })
  fireEvent.load(crop)

  expect(screen.getByRole('alert')).toHaveTextContent('The enlarged area cannot be shown')
})

it('shows advice next to the review without answering it', async () => {
  open({ items: [makeAnalysis(inspection)] })
  const advice = await screen.findByRole('region', { name: 'Advisory guidance' })

  expect(advice).toHaveTextContent('From the versioned rule set 1.0.0, not from the AI model')
  expect(advice).toHaveTextContent('Hold for qualified human review')
  expect(advice).toHaveTextContent('may disagree')
  expect(advice).toHaveTextContent('Your decision is recorded separately')
  expect(within(advice).getAllByRole('group')).toHaveLength(2)
  for (const option of screen.getAllByRole('radio')) expect(option).not.toBeChecked()
  expect(screen.getByLabelText('Your name')).toHaveAccessibleDescription(/nobody verifies it/)
})

it('says clearly that a mock result is not real, and can replace it', async () => {
  const backend = open({ items: [makeAnalysis(inspection)] })

  expect(await screen.findAllByText(/Mock result. These findings are invented/)).toHaveLength(2)
  expect(screen.getByText('0'.repeat(64))).toBeInTheDocument()
  expect(screen.getByText(/They are not probabilities/)).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button', { name: 'Replace test result' }))

  await waitFor(() =>
    expect(backend.sent(`${path}/analyses`)).toEqual([{ replaces_analysis_id: 'analysis-1' }]),
  )
})

it('marks the result of a real model as experimental and final', async () => {
  open({
    can_start: false,
    items: [
      makeAnalysis(inspection, {
        model_kind: 'model',
        model_name: 'gc10',
        detections: [makeDetection(1)],
      }),
    ],
  })

  expect(await screen.findByText('1 possible defect')).toBeInTheDocument()
  expect(screen.getByText('Trained model (experimental)')).toBeInTheDocument()
  // Next to the image and next to the summary
  const warnings = screen.getAllByRole('note')
  expect(warnings).toHaveLength(2)
  for (const warning of warnings) {
    expect(warning).toHaveTextContent('Experimental model, not approved for production')
  }
  expect(screen.queryByRole('button', { name: /Replace|Start/ })).not.toBeInTheDocument()
})

it('does not call steel without findings free of defects', async () => {
  open({ items: [makeAnalysis(inspection, { detections: [] })] })

  expect(await screen.findByText('No findings')).toBeInTheDocument()
  expect(screen.getByText(/does not prove that the steel is free of defects/)).toBeInTheDocument()
  expect(screen.getByText(/no proof of defect-free material/)).toBeInTheDocument()
  expect(screen.queryByText(/Hold for/)).not.toBeInTheDocument()
  // A person still has to decide, and nothing is chosen in advance.
  for (const option of screen.getAllByRole('radio')) expect(option).not.toBeChecked()
})

it.each([
  ['an error', () => apiError(500, 'internal_error', 'Something broke'), 'Something broke'],
  ['nonsense', () => Response.json({ supported: true, items: [{}] }), 'unexpected response'],
])('keeps the image and facts visible after %s', async (_name, answer, message) => {
  const backend = startFakeBackend([inspection])
  backend.overrides.set(`${path}/analyses`, answer)
  vi.spyOn(console, 'error').mockImplementation(() => {})
  renderApp(`/inspections/${inspection.id}`)

  expect(await screen.findByText('The analysis could not be loaded')).toBeInTheDocument()
  expect(screen.getByRole('alert')).toHaveTextContent(new RegExp(message, 'i'))
  expect(screen.getByRole('img', { name: /Original file/ })).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Save review' })).not.toBeInTheDocument()
})
