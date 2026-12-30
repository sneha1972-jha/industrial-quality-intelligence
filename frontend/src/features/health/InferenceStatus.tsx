import { useQuery } from '@tanstack/react-query'

import { ApiError } from '../../api/client'
import { fetchInferenceHealth, type InferenceHealth } from '../../api/health'
import { ConnectionStatus } from './ConnectionStatus'
import { REFRESH_INTERVAL_MS } from './refreshInterval'

function describe({ model_kind, model_name, model_version }: InferenceHealth): string {
  if (model_kind === 'mock') return 'Mock mode: results are invented for testing'
  const model = `${model_name}, version ${model_version}`
  return model_kind === 'smoke_test'
    ? `Smoke test, not a usable model: ${model}`
    : `Experimental model: ${model}`
}

/** Shows whether images can currently be analysed, and whether by a real model. */
export function InferenceStatus() {
  const query = useQuery({
    queryKey: ['inference'],
    queryFn: ({ signal }) => fetchInferenceHealth(signal),
    refetchInterval: REFRESH_INTERVAL_MS,
  })

  return (
    <ConnectionStatus
      query={query}
      checking="Checking AI service…"
      connected="AI service ready"
      details={describe}
      problem={(error) => {
        const code = error instanceof ApiError ? error.code : null
        if (code === 'inference_unavailable') {
          return {
            title: 'AI service unavailable',
            advice: 'Start the inference service. Everything else keeps working.',
          }
        }
        if (code === 'model_unavailable') {
          return {
            title: 'No AI model',
            advice: 'The inference service runs without a usable model package.',
          }
        }
        return {
          title: 'AI service status unknown',
          advice: 'The backend did not report whether images can be analysed.',
        }
      }}
    />
  )
}
