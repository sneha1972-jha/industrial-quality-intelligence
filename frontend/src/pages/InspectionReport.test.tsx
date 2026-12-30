import { act, fireEvent, screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'

import type { AnalysisList, SucceededAnalysis } from '../api/analyses'
import type { Inspection } from '../api/inspectionTypes'
import type { Review } from '../api/reviews'
import {
  apiError,
  makeAccount,
  makeAnalysis,
  makeDetection,
  makeInspection,
  startFakeBackend,
} from '../test/fakeBackend'
import { renderApp } from '../test/renderApp'

const inspection = makeInspection(1, { target: 'steel_surface', status: 'completed' })
const path = `/api/v1/inspections/${inspection.id}`

const review: Review = {
  id: 'review-1',
  analysis_id: 'analysis-1',
  reviewer: 'Test Person',
  reviewer_username: 'test.person',
  decision: 'accepted',
  notes: 'Both features are planned.',
  created_at: '2026-12-28T11:00:00Z',
  findings: [
    { detection_id: 'detection-1', verdict: 'rejected' },
    { detection_id: 'detection-2', verdict: 'confirmed' },
  ],
}

const print = vi.fn<() => void>()
beforeEach(() => {
  print.mockReset()
  vi.stubGlobal('print', print)
})

interface Options {
  analysis?: Partial<SucceededAnalysis>
  list?: Partial<AnalysisList>
  reviews?: Review[]
  changes?: Partial<Inspection>
}

function start({ analysis, list, reviews = [], changes }: Options = {}) {
  const backend = startFakeBackend([{ ...inspection, ...changes }])
  backend.analyses.set(inspection.id, {
    supported: true,
    can_start: false,
    items: [
      makeAnalysis(inspection, {
        model_kind: 'model',
        model_name: 'gc10-resnet50-1333',
        model_version: '1.0.0',
        model_sha256: 'cd'.repeat(32),
        confidence_threshold: 0.85,
        ...analysis,
      }),
    ],
    ...list,
  })
  backend.reviews.set(inspection.id, reviews)
  return backend
}

async function openReport(options?: Options) {
  start(options)
  const router = renderApp(`/inspections/${inspection.id}?view=report`)
  const report = await screen.findByRole('article', { name: 'Inspection report' })
  return { router, report }
}

const section = (report: HTMLElement, name: string | RegExp) =>
  within(report).getByRole('region', { name })
const fact = (element: HTMLElement, name: string) =>
  within(element).getByText(name, { selector: 'dt' }).nextElementSibling

function load(image: HTMLElement, width = 1200, height = 800) {
  Object.defineProperties(image, {
    naturalWidth: { value: width },
    naturalHeight: { value: height },
  })
  fireEvent.load(image)
}

it('identifies the inspection and the exact model', async () => {
  const { report } = await openReport()

  expect(within(report).getByRole('heading', { level: 2 })).toHaveTextContent(
    'Visual inspection report',
  )
  expect(report).toHaveTextContent('IQIP-0001AAAA-ANALYSIS-R0')
  const facts = section(report, '1. Inspection')
  expect(fact(facts, 'Inspection ID')).toHaveTextContent(inspection.id)
  expect(fact(facts, 'Batch reference')).toHaveTextContent('HEAT-1')
  expect(fact(facts, 'Inspected by')).toHaveTextContent('Ines Inspector')
  expect(fact(facts, 'Created by')).toHaveTextContent('Rita Reporter')
  expect(fact(facts, 'Inspection date')).toHaveTextContent('2026')
  expect(fact(facts, 'Target')).toHaveTextContent('Steel surface')
  expect(fact(facts, 'Inspection stage')).toHaveTextContent('Final')

  const findings = section(report, '3. AI findings')
  expect(fact(findings, 'Model')).toHaveTextContent('gc10-resnet50-1333, version 1.0.0')
  expect(fact(findings, 'Model SHA-256')).toHaveTextContent('cd'.repeat(32))
  expect(fact(findings, 'Minimum score')).toHaveTextContent('0.85')
  expect(fact(findings, 'Analysed')).toHaveTextContent('2026')
  expect(within(findings).getByRole('note')).toHaveTextContent('not approved for production')
})

it('shows the evidence of several findings at once', async () => {
  const { report } = await openReport()
  const findings = section(report, '3. AI findings')
  expect(findings).toHaveTextContent('Possible findings: 2')

  const first = section(findings, 'Finding 1')
  expect(first).toHaveTextContent('Finding 1: Weld line')
  expect(fact(first, 'Dataset name')).toHaveTextContent('2_hanfeng (ID 3)')
  expect(fact(first, 'Confidence score')).toHaveTextContent('0.89')
  expect(fact(first, 'Bounding box')).toHaveTextContent('x 120 to 360, y 80 to 480 px')
  expect(fact(first, 'Size')).toHaveTextContent('240 × 400 px')
  expect(first).toHaveTextContent('Human verdict: not given yet')

  // The crop is the box with a quarter of its longer side around it.
  const crop = within(first).getByRole('img', { name: 'Enlarged area of finding 1' })
  expect(crop).toHaveAttribute(
    'src',
    expect.stringContaining(`/images/${inspection.images[0]?.id}/`),
  )
  expect(crop.parentElement).toHaveStyle({ aspectRatio: '440 / 580' })
  expect(crop.style.left).toBe(`${(-20 / 440) * 100}%`)
  expect(crop.style.width).toBe(`${(1200 / 440) * 100}%`)

  // The outline of the finding is part of the enlarged picture.
  expect(crop.nextElementSibling).toHaveStyle({ width: `${(240 / 440) * 100}%` })

  const second = section(findings, 'Finding 2')
  expect(
    within(second).getByRole('img', { name: 'Enlarged area of finding 2' }),
  ).toBeInTheDocument()
  expect(report).not.toHaveTextContent('%')
})

it('shows the original once without and once with every box', async () => {
  const { report } = await openReport()
  const images = within(report).getAllByRole('img', { name: /Original file/ })
  expect(images).toHaveLength(2)
  for (const image of images) load(image)

  const overlay = within(report).getByRole('group', { name: 'Findings on the image' })
  expect(overlay.children).toHaveLength(2)
  const label = within(overlay).getByText('1 · Weld line 0.89')
  expect(label.parentElement).toHaveStyle({ left: '10%', top: '10%', width: '20%', height: '50%' })
  // On paper, nothing can be selected.
  expect(within(overlay).queryByRole('button')).not.toBeInTheDocument()
})

it('shows no box and no crop at a wrong position', async () => {
  const { report } = await openReport({ analysis: { detections: [makeDetection(1)] } })
  for (const image of within(report).getAllByRole('img')) load(image, 800, 1200)

  expect(within(report).queryByRole('group', { name: /Findings/ })).not.toBeInTheDocument()
  expect(report).toHaveTextContent('The findings cannot be drawn')
  expect(report).toHaveTextContent('The enlarged area cannot be shown')
})

it('advises to hold the part, separately from the AI and the person', async () => {
  const { report } = await openReport({ analysis: { detections: [makeDetection(1)] } })
  const advice = section(report, '4. Advisory guidance')

  expect(advice).toHaveTextContent('From rule set 1.0.1')
  expect(advice).toHaveTextContent('Hold for qualified human review')
  expect(advice).toHaveTextContent('not a validated repair procedure')
  expect(advice).toHaveTextContent('none of them is recommended')
  expect(section(advice, 'Guidance for Weld line')).toHaveTextContent('may be normal')
  expect(section(report, '3. AI findings')).toHaveTextContent('From the AI model')
  expect(section(report, '5. Human decision')).toHaveTextContent('From people')
  expect(section(report, '5. Human decision')).toHaveTextContent('No person has decided yet')
  expect(section(report, '6. Limitations')).toHaveTextContent('Human review is mandatory')
})

it('gives the guidance of a class only once', async () => {
  const { report } = await openReport({
    analysis: { detections: [makeDetection(1), makeDetection(2)] },
  })
  expect(within(report).getAllByRole('region', { name: /^Guidance for/ })).toHaveLength(1)
  expect(within(report).getAllByRole('region', { name: /^Finding \d/ })).toHaveLength(2)
})

it('sends a finding of an unknown class to a person', async () => {
  const { report } = await openReport({
    analysis: { detections: [makeDetection(1, { class_label: 'New class' })] },
  })
  expect(section(report, 'Guidance for New class')).toHaveTextContent('does not know the class')
})

it('does not call a part without findings free of defects', async () => {
  const { report } = await openReport({ analysis: { detections: [] } })

  expect(report).toHaveTextContent('Possible findings: 0')
  expect(report).toHaveTextContent('That is no proof of defect-free material')
  expect(section(report, '4. Advisory guidance')).toHaveTextContent(
    'None. A qualified person must inspect the whole image.',
  )
  expect(within(report).queryByRole('region', { name: /^Finding \d/ })).not.toBeInTheDocument()
})

it('keeps the human decision independent of the guidance', async () => {
  const { report } = await openReport({
    changes: { review_status: 'accepted' },
    reviews: [
      review,
      {
        ...review,
        id: 'review-0',
        reviewer: 'First Person',
        reviewer_username: null,
        decision: 'needs_follow_up',
      },
    ],
  })
  const decision = section(report, '5. Human decision')

  // The person accepted the part although the rule set says "hold".
  expect(fact(decision, 'Current decision')).toHaveTextContent('Part accepted')
  expect(fact(decision, 'Reviewer')).toHaveTextContent('Test Person (test.person)')
  expect(decision).toHaveTextContent('Both features are planned.')
  expect(within(decision).getAllByRole('listitem')).toHaveLength(2)
  // A review from the time before accounts must not look verified.
  expect(decision).toHaveTextContent('First Person (typed name, not verified)')
  expect(report).toHaveTextContent('Accepted by a person')
  expect(report).toHaveTextContent('Hold for qualified human review')
  expect(section(report, 'Finding 1')).toHaveTextContent('Human verdict: finding rejected')
  expect(section(report, 'Finding 2')).toHaveTextContent('Human verdict: finding accepted')
})

it('warns if the decision belongs to an earlier AI result', async () => {
  const { report } = await openReport({ reviews: [{ ...review, analysis_id: 'older' }] })
  expect(section(report, '5. Human decision')).toHaveTextContent(
    'This decision was not based on the AI result in this report',
  )
})

it.each<[string, Partial<AnalysisList>, string]>([
  ['no analysis', { items: [] }, 'The image has not been analysed.'],
  ['an unsupported part', { supported: false, items: [] }, 'only supports photographs of steel'],
  [
    'a failed analysis',
    {
      items: [
        {
          id: 'a',
          image_id: 'b',
          status: 'failed',
          created_at: review.created_at,
          finished_at: review.created_at,
          error_code: 'inference_timeout',
        },
      ],
    },
    'took too long',
  ],
])('says clearly that there is %s', async (_case, list, message) => {
  const { report } = await openReport({ list })
  expect(section(report, '3. AI findings')).toHaveTextContent(message)
  expect(report).not.toHaveTextContent('Possible findings')
})

it('marks a mock result as invented', async () => {
  const { report } = await openReport({ analysis: { model_kind: 'mock' } })
  expect(report).toHaveTextContent('These findings are invented to test the software')
})

it('creates no report with missing parts', async () => {
  const backend = start()
  backend.overrides.set(`${path}/reports`, () => apiError(500, 'internal_error', 'Broken'))
  renderApp(`/inspections/${inspection.id}?view=report`)

  expect(await screen.findByText('The report could not be created')).toBeInTheDocument()
  expect(screen.queryByRole('article')).not.toBeInTheDocument()
  expect(screen.queryByRole('button', { name: /Print/ })).not.toBeInTheDocument()
})

it('prints when every image is loaded, with the reference as file name', async () => {
  const { report } = await openReport()
  const images = within(report).getAllByRole('img')
  const [slow] = images
  for (const image of images) {
    Object.defineProperty(image, 'complete', { value: image !== slow, configurable: true })
  }
  document.title = 'Before'

  fireEvent.click(screen.getByRole('button', { name: 'Print / Save as PDF' }))
  expect(await screen.findByRole('button', { name: 'Preparing…' })).toBeInTheDocument()
  expect(print).not.toHaveBeenCalled()

  if (slow) load(slow)
  await waitFor(() => expect(print).toHaveBeenCalledOnce())
  expect(document.title).toBe('IQIP-0001AAAA-ANALYSIS-R0')
  act(() => void window.dispatchEvent(new Event('afterprint')))
  expect(document.title).toBe('Before')
})

it('prints neither navigation nor controls', async () => {
  const { report } = await openReport()
  const isPrinted = (element: Element) => element.closest('.print\\:hidden, [hidden]') === null

  expect(within(report).queryAllByRole('button')).toEqual([])
  expect(report.querySelectorAll('input, select, textarea, form')).toHaveLength(0)
  const controls = [...document.querySelectorAll('nav, button, form, input, textarea')]
  expect(controls.length).toBeGreaterThan(5)
  expect(controls.filter(isPrinted)).toEqual([])
  for (const link of document.querySelectorAll('main a')) expect(isPrinted(link)).toBe(false)
  expect(isPrinted(report)).toBe(true)
  expect(section(report, 'Finding 1')).toHaveClass('print:break-inside-avoid')
  expect(report).toHaveTextContent('Signature')
})

it('keeps a review in progress while the report is open', async () => {
  start()
  const router = renderApp(`/inspections/${inspection.id}`)
  fireEvent.change(await screen.findByLabelText('Notes (optional)'), {
    target: { value: 'Half done' },
  })

  fireEvent.click(screen.getByRole('link', { name: 'Report' }))
  expect(await screen.findByRole('article', { name: 'Inspection report' })).toBeInTheDocument()
  expect(router.state.location.search).toBe('?view=report')
  expect(screen.queryByRole('form')).not.toBeInTheDocument()

  fireEvent.click(screen.getByRole('link', { name: 'Inspection' }))
  expect(await screen.findByLabelText('Notes (optional)')).toHaveValue('Half done')
  expect(screen.queryByRole('article')).not.toBeInTheDocument()
})

it('records the export before the print dialog opens', async () => {
  const backend = start()
  renderApp(`/inspections/${inspection.id}?view=report`)
  const button = await screen.findByRole('button', { name: 'Print / Save as PDF' })
  for (const image of document.querySelectorAll('article img')) {
    Object.defineProperty(image, 'complete', { value: true })
  }
  backend.overrides.set(`${path}/reports/exports`, () => apiError(500, 'internal_error', 'Broken'))

  fireEvent.click(button)
  expect(await screen.findByText('The report was not exported. Broken')).toBeInTheDocument()
  expect(print).not.toHaveBeenCalled()

  backend.overrides.clear()
  fireEvent.click(screen.getByRole('button', { name: 'Print / Save as PDF' }))
  await waitFor(() => expect(print).toHaveBeenCalledOnce())
  expect(backend.sent(`${path}/reports/exports`)).toEqual(
    Array(2).fill({ reference: 'IQIP-0001AAAA-ANALYSIS-R0' }),
  )
  // Opening the report once is one entry in the audit log.
  expect(backend.sent(`${path}/reports`)).toHaveLength(1)
})

it('is not created for a person who may not see reports', async () => {
  const backend = start()
  backend.session.account = makeAccount({ permissions: ['inspection:read', 'review:read'] })
  renderApp(`/inspections/${inspection.id}?view=report`)

  expect(await screen.findByText('Your account cannot open this page')).toBeInTheDocument()
  expect(backend.sent(`${path}/reports`)).toEqual([])
})
