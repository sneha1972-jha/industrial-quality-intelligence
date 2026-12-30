import { vi } from 'vitest'

import type { Account } from '../api/accounts'
import type { AnalysisList, Detection, SucceededAnalysis } from '../api/analyses'
import type { Inspection } from '../api/inspectionTypes'
import type { Review } from '../api/reviews'

/** One example record. It only exists in tests. */
export function makeInspection(number: number, changes: Partial<Inspection> = {}): Inspection {
  const suffix = String(number).padStart(4, '0')
  return {
    id: `${suffix}aaaa-0000-4000-8000-000000000000`,
    target: 'weld',
    imaging_method: 'visual',
    stage: 'final',
    batch_reference: `HEAT-${number}`,
    status: 'pending',
    review_status: 'not_reviewed',
    created_by: 'Ines Inspector',
    created_at: '2026-12-27T10:00:00Z',
    updated_at: '2026-12-27T10:00:00Z',
    images: [
      {
        id: `${suffix}bbbb-0000-4000-8000-000000000000`,
        original_filename: `plate-${number}.png`,
        media_type: 'image/png',
        byte_size: 1536,
        width: 1200,
        height: 800,
        sha256: 'ab'.repeat(32),
        created_at: '2026-12-27T10:00:00Z',
      },
    ],
    ...changes,
  }
}

export function makeDetection(position: number, changes: Partial<Detection> = {}): Detection {
  return {
    id: `detection-${position}`,
    position,
    class_id: 3,
    class_name: '2_hanfeng',
    class_label: 'Weld line',
    confidence: 0.9 - position / 100,
    x1: 120,
    y1: 80,
    x2: 360,
    y2: 480,
    ...changes,
  }
}

/** An invented result for the first image of an inspection. */
export function makeAnalysis(
  inspection: Inspection,
  changes: Partial<SucceededAnalysis> = {},
): SucceededAnalysis {
  return {
    id: 'analysis-1',
    image_id: inspection.images[0]?.id ?? '',
    status: 'succeeded',
    created_at: '2026-12-28T10:00:00Z',
    finished_at: '2026-12-28T10:00:05Z',
    model_kind: 'mock',
    model_name: 'mock-no-real-model',
    model_version: '0.0.0-mock',
    model_sha256: '0'.repeat(64),
    schema_version: '1.0',
    confidence_threshold: 0.5,
    image_width: 1200,
    image_height: 800,
    detections: [
      makeDetection(1),
      makeDetection(2, {
        class_id: 8,
        class_name: '7_yiwu',
        class_label: 'Inclusion',
        x1: 900,
        x2: 1200,
        y1: 0,
        y2: 200,
      }),
    ],
    ...changes,
  }
}

/** A person with every role. Tests about permissions use fewer. */
export function makeAccount(changes: Partial<Account> = {}): Account {
  return {
    username: 'test.person',
    full_name: 'Test Person',
    roles: ['inspector', 'quality_reviewer', 'quality_manager', 'administrator'],
    permissions: [
      'inspection:read',
      'inspection:create',
      'analysis:start',
      'review:read',
      'review:create',
      'report:create',
      'user:manage',
      'audit:read',
    ],
    must_change_password: false,
    ...changes,
  }
}

export const apiError = (status: number, code: string, detail: string, errors?: unknown) =>
  Response.json({ detail, code, errors }, { status })

type Responder = (url: URL, init?: RequestInit) => Response | Promise<Response>

/**
 * Replaces the network with a small copy of the documented API (docs/api.md).
 * The real API client, cache and pages run. `overrides` replaces the answer for a path.
 */
/** The session of the newest fake backend. */
let currentSession: { account: Account | null } | undefined
export const loggedInAccount = () => currentSession?.account

export function startFakeBackend(inspections: Inspection[] = []) {
  const overrides = new Map<string, Responder>()

  const analyses = new Map<string, AnalysisList>()
  const reviews = new Map<string, Review[]>()
  const session = { account: makeAccount() as Account | null }
  currentSession = session

  function respond(url: URL, init?: RequestInit): Response | Promise<Response> {
    const override = overrides.get(url.pathname)
    if (override) return override(url, init)

    if (url.pathname === '/api/v1/auth/me') {
      return session.account
        ? Response.json(session.account)
        : apiError(401, 'not_authenticated', 'Log in to continue')
    }
    if (url.pathname === '/health') {
      return Response.json({ status: 'ok', service: 'IQIP API', version: '0.1.0' })
    }
    if (url.pathname === '/health/ready') {
      return Response.json({ status: 'ready', database: 'ok' })
    }
    if (url.pathname === '/health/inference') {
      return Response.json({
        status: 'ready',
        model_kind: 'mock',
        model_name: 'mock-no-real-model',
        model_version: '0.0.0-mock',
      })
    }
    const [, owner = '', part] = /^\/api\/v1\/inspections\/([^/]+)\/(.+)$/.exec(url.pathname) ?? []
    const inspection = inspections.find(({ id }) => id === owner)
    const supported = inspection?.target === 'steel_surface'
    const analysisList = analyses.get(owner) ?? { supported, can_start: supported, items: [] }
    const reviewList = { items: reviews.get(owner) ?? [] }
    if (part === 'analyses') return Response.json(analysisList)
    if (part === 'reviews') return Response.json(reviewList)
    if (part === 'reports') {
      return Response.json({
        reference: 'IQIP-0001AAAA-ANALYSIS-R0',
        created_at: '2026-12-30T10:00:00Z',
        created_by: 'Rita Reporter',
        inspection,
        analyses: analysisList,
        reviews: reviewList,
      })
    }
    if (part === 'reports/exports') return Response.json(JSON.parse(String(init?.body)))
    if (url.pathname === '/api/v1/inspections') {
      const { limit, offset, ...filters } = Object.fromEntries(url.searchParams)
      const matches = inspections.filter((inspection) =>
        Object.entries(filters).every(
          ([name, value]) => inspection[name as keyof Inspection] === value,
        ),
      )
      const start = Number(offset)
      return Response.json({
        items: matches.slice(start, start + Number(limit)),
        total: matches.length,
        limit: Number(limit),
        offset: start,
      })
    }
    const id = url.pathname.replace('/api/v1/inspections/', '')
    const found = inspections.find((inspection) => inspection.id === id)
    return found
      ? Response.json(found)
      : apiError(404, 'inspection_not_found', 'The inspection does not exist')
  }

  const fetchMock = vi.fn<typeof fetch>(async (input, init) =>
    respond(new URL(String(input)), init),
  )
  vi.stubGlobal('fetch', fetchMock)
  const requests = (path: string) =>
    fetchMock.mock.calls
      .map(([input]) => new URL(String(input)))
      .filter((url) => url.pathname === path)
  /** The bodies of all POST requests to a path. */
  const sent = (path: string) =>
    fetchMock.mock.calls
      .filter(([input, init]) => init?.method === 'POST' && String(input).endsWith(path))
      .map(([, init]) => JSON.parse(String(init?.body ?? 'null')) as Record<string, unknown>)
  return { inspections, overrides, analyses, reviews, session, requests, sent }
}

/** Stands in for XMLHttpRequest, so that tests decide how an upload proceeds. */
export class FakeUpload {
  static all: FakeUpload[] = []

  status = 0
  responseText = ''
  withCredentials = false
  address = ''
  form = new FormData()
  readonly upload = new EventTarget()
  private readonly events = new EventTarget()

  constructor() {
    FakeUpload.all.push(this)
  }

  addEventListener(type: string, listener: EventListener) {
    this.events.addEventListener(type, listener)
  }

  open(method: string, url: string) {
    this.address = `${method} ${url}`
  }

  send(form: FormData) {
    this.form = form
  }

  progress(loaded: number, total: number) {
    this.upload.dispatchEvent(
      new ProgressEvent('progress', { lengthComputable: true, loaded, total }),
    )
  }

  answer(status: number, body: unknown) {
    this.status = status
    this.responseText = typeof body === 'string' ? body : JSON.stringify(body)
    this.events.dispatchEvent(new Event('load'))
  }

  breakConnection() {
    this.events.dispatchEvent(new Event('error'))
  }
}

export function startFakeUploads() {
  FakeUpload.all = []
  vi.stubGlobal('XMLHttpRequest', FakeUpload)
}
