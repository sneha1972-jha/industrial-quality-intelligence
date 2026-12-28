import { QueryClient } from '@tanstack/react-query'

import { ApiError } from './api/client'

/** One retry hides a brief problem. A refused request would only be refused again. */
function shouldRetry(failureCount: number, error: Error): boolean {
  const wasRefused = error instanceof ApiError && error.status < 500
  return failureCount < 1 && !wasRefused
}

export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      // The backend runs on this computer, so requests must work without an internet connection.
      queries: { retry: shouldRetry, networkMode: 'always' },
      mutations: { networkMode: 'always' },
    },
  })
}
