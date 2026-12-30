import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { fetchAnalyses, startAnalysis } from '../../api/analyses'
import { errorMessage } from '../../api/errorMessage'
import { useNotify } from '../../components/notifications'
import { inspectionKeys, PROGRESS_INTERVAL_MS } from '../inspections/queries'

export function useAnalyses(inspectionId: string) {
  return useQuery({
    queryKey: inspectionKeys.analyses(inspectionId),
    queryFn: ({ signal }) => fetchAnalyses(inspectionId, signal),
    refetchInterval: ({ state }) =>
      state.data?.items[0]?.status === 'running' ? PROGRESS_INTERVAL_MS : false,
  })
}

export function useStartAnalysis(inspectionId: string) {
  const queryClient = useQueryClient()
  const notify = useNotify()
  return useMutation({
    mutationFn: (replaces: string | null) => startAnalysis(inspectionId, replaces),
    onError: (error) =>
      notify('error', `The analysis could not be started. ${errorMessage(error)}`),
    // Also after a failure: somebody else may have started it.
    onSettled: () => queryClient.invalidateQueries({ queryKey: inspectionKeys.all }),
  })
}
