import type { UseQueryResult } from '@tanstack/react-query'
import type { ReactNode } from 'react'

import { secondaryButton } from '../../components/styles'
import { useQueryError } from '../../hooks/useQueryError'

interface ConnectionStatusProps<T> {
  query: UseQueryResult<T>
  checking: string
  connected: string
  details: (data: T) => ReactNode
  problem: (error: unknown) => { title: string; advice: string }
}

/** Shows whether something the platform depends on can currently be reached. */
export function ConnectionStatus<T>({
  query,
  checking,
  connected,
  details,
  problem,
}: ConnectionStatusProps<T>) {
  const failure = useQueryError(query)

  // Check errors first: after a failed refresh, `data` still holds the old success.
  if (failure) {
    const { title, advice } = problem(failure.error)
    return (
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div role="alert">
          <p className="flex items-center gap-2 font-medium text-red-800">
            <StatusDot className="bg-red-600" />
            {title}
          </p>
          <p className="mt-1 text-sm text-slate-600">{advice}</p>
        </div>
        {/* Not disabled while checking, because that would lose keyboard focus. */}
        <button type="button" onClick={failure.onRetry} className={secondaryButton}>
          {failure.isRetrying ? 'Checking…' : 'Try again'}
        </button>
      </div>
    )
  }

  return (
    <div role="status">
      {query.data === undefined ? (
        <p className="flex items-center gap-2 text-slate-600">
          <StatusDot className="bg-slate-400" />
          {checking}
        </p>
      ) : (
        <>
          <p className="flex items-center gap-2 font-medium text-emerald-800">
            <StatusDot className="bg-emerald-600" />
            {connected}
          </p>
          <p className="mt-1 text-sm text-slate-600">{details(query.data)}</p>
        </>
      )}
    </div>
  )
}

function StatusDot({ className }: { className: string }) {
  return <span aria-hidden="true" className={`size-2.5 shrink-0 rounded-full ${className}`} />
}
