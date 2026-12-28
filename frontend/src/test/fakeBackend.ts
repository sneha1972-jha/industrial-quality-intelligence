import { vi } from 'vitest'

import type { Inspection } from '../api/inspectionTypes'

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

export const apiError = (status: number, code: string, detail: string, errors?: unknown) =>
  Response.json({ detail, code, errors }, { status })

type Responder = (url: URL) => Response | Promise<Response>

/**
 * Replaces the network with a small copy of the documented API (docs/api.md).
 * The real API client, cache and pages run. `overrides` replaces the answer for a path.
 */
export function startFakeBackend(inspections: Inspection[] = []) {
  const overrides = new Map<string, Responder>()

  function respond(url: URL): Response | Promise<Response> {
    const override = overrides.get(url.pathname)
    if (override) return override(url)

    if (url.pathname === '/health') {
      return Response.json({ status: 'ok', service: 'IQIP API', version: '0.1.0' })
    }
    if (url.pathname === '/health/ready') {
      return Response.json({ status: 'ready', database: 'ok' })
    }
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

  const fetchMock = vi.fn<typeof fetch>(async (input) => respond(new URL(String(input))))
  vi.stubGlobal('fetch', fetchMock)
  const requests = (path: string) =>
    fetchMock.mock.calls
      .map(([input]) => new URL(String(input)))
      .filter((url) => url.pathname === path)
  return { inspections, overrides, requests }
}

/** Stands in for XMLHttpRequest, so that tests decide how an upload proceeds. */
export class FakeUpload {
  static all: FakeUpload[] = []

  status = 0
  responseText = ''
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
