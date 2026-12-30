import { apiBaseUrl } from '../config'

export interface FieldError {
  field: string
  message: string
}

/** An error response from the backend. `code` is stable, `message` is readable. */
export class ApiError extends Error {
  override name = 'ApiError'

  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly fieldErrors: FieldError[] = [],
  ) {
    super(message)
  }
}

/** The backend answered, but not in the documented format. */
export class UnexpectedResponseError extends Error {
  override name = 'UnexpectedResponseError'
}

export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

function parseJson(text: string): unknown {
  try {
    return JSON.parse(text)
  } catch {
    return undefined
  }
}

function toApiError(status: number, body: unknown): ApiError {
  // A proxy or crashed server may send something other than the documented format.
  if (!isRecord(body) || typeof body.code !== 'string' || typeof body.detail !== 'string') {
    return new ApiError(status, 'unknown_error', `The backend reported an error (${status}).`)
  }
  const errors = Array.isArray(body.errors) ? body.errors : []
  const fieldErrors = errors.filter(
    (item): item is FieldError =>
      isRecord(item) && typeof item.field === 'string' && typeof item.message === 'string',
  )
  return new ApiError(status, body.code, body.detail, fieldErrors)
}

/**
 * Turn a raw response into checked data, or throw.
 *
 * TypeScript types vanish at runtime, so `isExpected` checks what the server really sent.
 */
export function readResponse<T>(
  status: number,
  text: string,
  isExpected: (value: unknown) => value is T,
): T {
  const body = parseJson(text)
  if (status < 200 || status > 299) {
    throw toApiError(status, body)
  }
  if (!isExpected(body)) {
    throw new UnexpectedResponseError('The backend sent an unexpected response')
  }
  return body
}

/** Send data to the backend and check the answer. */
export async function postJson<T>(
  path: string,
  body: unknown,
  isExpected: (value: unknown) => value is T,
): Promise<T> {
  const response = await fetch(`${apiBaseUrl}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(15_000),
  })
  return readResponse(response.status, await response.text(), isExpected)
}

interface GetOptions {
  signal: AbortSignal
  timeoutMs?: number
}

/** Send a GET request to the backend and check the answer. */
export async function getJson<T>(
  path: string,
  isExpected: (value: unknown) => value is T,
  { signal, timeoutMs = 15_000 }: GetOptions,
): Promise<T> {
  const response = await fetch(`${apiBaseUrl}${path}`, {
    // Stop when the component goes away or the backend takes too long.
    signal: AbortSignal.any([signal, AbortSignal.timeout(timeoutMs)]),
  })
  return readResponse(response.status, await response.text(), isExpected)
}
