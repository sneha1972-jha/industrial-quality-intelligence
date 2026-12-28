import { keepPreviousData, useQuery } from '@tanstack/react-query'

import {
  fetchInspection,
  fetchInspectionCounts,
  fetchInspections,
  type InspectionQuery,
} from '../../api/inspections'

/** Every key starts with "inspections", so one call can refresh all of them. */
export const inspectionKeys = {
  all: ['inspections'] as const,
  list: (query: InspectionQuery) => ['inspections', 'list', query] as const,
  counts: () => ['inspections', 'counts'] as const,
  detail: (id: string) => ['inspections', 'detail', id] as const,
}

export function useInspectionList(query: InspectionQuery) {
  return useQuery({
    queryKey: inspectionKeys.list(query),
    queryFn: ({ signal }) => fetchInspections(query, signal),
    // Keep the old rows visible while the next page or filter loads.
    placeholderData: keepPreviousData,
  })
}

export function useInspectionCounts() {
  return useQuery({
    queryKey: inspectionKeys.counts(),
    queryFn: ({ signal }) => fetchInspectionCounts(signal),
  })
}

export function useInspection(id: string) {
  return useQuery({
    queryKey: inspectionKeys.detail(id),
    queryFn: ({ signal }) => fetchInspection(id, signal),
  })
}
