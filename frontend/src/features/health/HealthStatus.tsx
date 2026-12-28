import { useQuery } from '@tanstack/react-query'

import { fetchHealth } from '../../api/health'
import { ConnectionStatus } from './ConnectionStatus'
import { REFRESH_INTERVAL_MS } from './refreshInterval'

/** Shows whether the backend API can currently be reached. */
export function HealthStatus() {
  const query = useQuery({
    queryKey: ['health'],
    queryFn: ({ signal }) => fetchHealth(signal),
    refetchInterval: REFRESH_INTERVAL_MS,
  })

  return (
    <ConnectionStatus
      query={query}
      checking="Checking backend connection…"
      connected="Backend connected"
      details={(health) => `${health.service}, version ${health.version}`}
      problem={() => ({
        title: 'Backend unavailable',
        advice: 'Check that the backend server is running, then try again.',
      })}
    />
  )
}
