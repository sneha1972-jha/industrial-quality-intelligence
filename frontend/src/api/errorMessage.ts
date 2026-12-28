import { ApiError, UnexpectedResponseError } from './client'

/** Explain any request error in words that help the user. */
export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.code === 'database_unavailable') {
      return 'The database is not available. Check that PostgreSQL is running, then try again.'
    }
    return error.message
  }
  if (error instanceof UnexpectedResponseError) {
    return 'The backend sent an unexpected response. Its version may not match this application.'
  }
  if (error instanceof DOMException && error.name === 'TimeoutError') {
    return 'The backend took too long to answer. Please try again.'
  }
  return 'The backend cannot be reached. Check that it is running, then try again.'
}
