import { getJson, isRecord } from './client'

const HEALTH_TIMEOUT_MS = 5000
// The backend itself waits up to 5 seconds for each address of the database server.
const READINESS_TIMEOUT_MS = 15_000

export interface Health {
  status: 'ok'
  service: string
  version: string
}

export interface Readiness {
  status: 'ready'
  database: 'ok'
}

function isHealth(value: unknown): value is Health {
  return (
    isRecord(value) &&
    value.status === 'ok' &&
    typeof value.service === 'string' &&
    typeof value.version === 'string'
  )
}

function isReadiness(value: unknown): value is Readiness {
  return isRecord(value) && value.status === 'ready' && value.database === 'ok'
}

/** Is the backend running? Throws if it is unreachable or responds badly. */
export function fetchHealth(signal: AbortSignal): Promise<Health> {
  return getJson('/health', isHealth, { signal, timeoutMs: HEALTH_TIMEOUT_MS })
}

/** Does the database answer? Throws an ApiError with code "database_unavailable" if not. */
export function fetchReadiness(signal: AbortSignal): Promise<Readiness> {
  return getJson('/health/ready', isReadiness, { signal, timeoutMs: READINESS_TIMEOUT_MS })
}
