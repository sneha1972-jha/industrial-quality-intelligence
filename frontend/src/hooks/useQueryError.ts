import type { UseQueryResult } from '@tanstack/react-query'
import { useState } from 'react'

interface QueryError {
  error: unknown
  isRetrying: boolean
  onRetry: () => void
}

/**
 * Return the error of a query, or null while it is loading or successful.
 *
 * If no request has ever succeeded, TanStack Query clears `error` during a retry.
 * This keeps the last one, so that the message and the focused button stay in place.
 */
export function useQueryError(query: UseQueryResult<unknown>): QueryError | null {
  const [lastError, setLastError] = useState(query.error)
  if (query.error && query.error !== lastError) setLastError(query.error)

  // Placeholder data belongs to the previous page or filter, not to this request.
  const hasOwnData = query.data !== undefined && !query.isPlaceholderData
  const hasNeverSucceeded = !hasOwnData && query.errorUpdateCount > 0
  if (!query.isError && !hasNeverSucceeded) return null
  return {
    error: query.error ?? lastError,
    isRetrying: query.isFetching,
    // `cancelRefetch: false` makes extra clicks join the request in progress.
    onRetry: () => void query.refetch({ cancelRefetch: false }),
  }
}
