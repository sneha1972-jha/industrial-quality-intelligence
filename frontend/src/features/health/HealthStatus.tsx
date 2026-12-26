import { useQuery } from '@tanstack/react-query'

import { fetchHealth } from '../../api/health'

const REFRESH_INTERVAL_MS = 30_000

/** Shows whether the backend API can currently be reached. */
export function HealthStatus() {
  const { data, isError, errorUpdateCount, isFetching, refetch } = useQuery({
    queryKey: ['health'],
    queryFn: ({ signal }) => fetchHealth(signal),
    refetchInterval: REFRESH_INTERVAL_MS,
  })

  // If no request has ever succeeded, TanStack Query clears `isError` during a retry.
  // Counting errors keeps the message and button in place until a request succeeds.
  const hasNeverSucceeded = data === undefined && errorUpdateCount > 0

  // Check errors first: after a failed refresh, `data` still holds the old success.
  if (isError || hasNeverSucceeded) {
    return (
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div role="alert">
          <p className="flex items-center gap-2 font-medium text-red-800">
            <StatusDot className="bg-red-600" />
            Backend unavailable
          </p>
          <p className="mt-1 text-sm text-slate-600">
            Check that the backend server is running, then try again.
          </p>
        </div>
        {/* Not disabled while checking, because that would lose keyboard focus.
            `cancelRefetch: false` makes extra clicks join the request in progress. */}
        <button
          type="button"
          onClick={() => void refetch({ cancelRefetch: false })}
          className="rounded border border-slate-400 px-4 py-2 text-sm font-medium hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-700"
        >
          {isFetching ? 'Checking…' : 'Try again'}
        </button>
      </div>
    )
  }

  return (
    <div role="status">
      {data ? (
        <>
          <p className="flex items-center gap-2 font-medium text-emerald-800">
            <StatusDot className="bg-emerald-600" />
            Backend connected
          </p>
          <p className="mt-1 text-sm text-slate-600">
            {data.service}, version {data.version}
          </p>
        </>
      ) : (
        <p className="flex items-center gap-2 text-slate-600">
          <StatusDot className="bg-slate-400" />
          Checking backend connection…
        </p>
      )}
    </div>
  )
}

function StatusDot({ className }: { className: string }) {
  return <span aria-hidden="true" className={`size-2.5 rounded-full ${className}`} />
}
