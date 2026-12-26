import { apiBaseUrl } from '../config'

const REQUEST_TIMEOUT_MS = 5000

export interface Health {
  status: 'ok'
  service: string
  version: string
}

/** TypeScript types vanish at runtime, so check what the server really sent. */
function isHealth(value: unknown): value is Health {
  if (typeof value !== 'object' || value === null) return false
  const candidate = value as Record<string, unknown>
  return (
    candidate.status === 'ok' &&
    typeof candidate.service === 'string' &&
    typeof candidate.version === 'string'
  )
}

/** Fetch backend health. Throws if the backend is unreachable or responds badly. */
export async function fetchHealth(signal: AbortSignal): Promise<Health> {
  const response = await fetch(`${apiBaseUrl}/health`, {
    // Stop when the component goes away or the backend takes too long.
    signal: AbortSignal.any([signal, AbortSignal.timeout(REQUEST_TIMEOUT_MS)]),
  })
  if (!response.ok) {
    throw new Error(`Health check failed with status ${response.status}`)
  }

  const body: unknown = await response.json()
  if (!isHealth(body)) {
    throw new Error('Health check returned an unexpected response')
  }
  return body
}
