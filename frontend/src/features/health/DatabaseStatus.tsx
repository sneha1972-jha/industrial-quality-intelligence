import { useQuery } from '@tanstack/react-query'

import { ApiError } from '../../api/client'
import { fetchReadiness } from '../../api/health'
import { ConnectionStatus } from './ConnectionStatus'
import { REFRESH_INTERVAL_MS } from './refreshInterval'

/** Shows whether the backend can currently use its database. */
export function DatabaseStatus() {
  const query = useQuery({
    queryKey: ['readiness'],
    queryFn: ({ signal }) => fetchReadiness(signal),
    refetchInterval: REFRESH_INTERVAL_MS,
  })

  return (
    <ConnectionStatus
      query={query}
      checking="Checking database…"
      connected="Database ready"
      details={() => 'Inspections can be saved and read'}
      problem={(error) =>
        error instanceof ApiError && error.code === 'database_unavailable'
          ? {
              title: 'Database unavailable',
              advice: 'Check that the PostgreSQL service is running, then try again.',
            }
          : {
              title: 'Database status unknown',
              advice: 'The backend did not report whether its database is ready.',
            }
      }
    />
  )
}
