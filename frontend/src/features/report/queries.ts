import { useQuery } from '@tanstack/react-query'

import { createReport } from '../../api/reports'

/** Creates the report once when it is opened. Every creation is an entry in the audit log. */
export function useReport(inspectionId: string) {
  return useQuery({
    queryKey: ['report', inspectionId],
    queryFn: () => createReport(inspectionId),
    staleTime: Infinity,
    gcTime: 0,
    refetchOnReconnect: false,
    refetchOnWindowFocus: false,
  })
}
