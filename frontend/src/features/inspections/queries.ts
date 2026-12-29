import { keepPreviousData, useQuery } from '@tanstack/react-query'

import {
  fetchInspection,
  fetchInspectionCounts,
  fetchInspections,
  type InspectionQuery,
} from '../../api/inspections'

/** How often a page asks for news while an analysis is running. */
export const PROGRESS_INTERVAL_MS = 2000
const LIST_PROGRESS_INTERVAL_MS = 5000

/** Every key starts with "inspections", so one call can refresh all of them. */
export const inspectionKeys = {
  all: ['inspections'] as const,
  list: (query: InspectionQuery) => ['inspections', 'list', query] as const,
  counts: () => ['inspections', 'counts'] as const,
  detail: (id: string) => ['inspections', 'detail', id] as const,
  analyses: (id: string) => ['inspections', 'analyses', id] as const,
  reviews: (id: string) => ['inspections', 'reviews', id] as const,
}

export function useInspectionList(query: InspectionQuery) {
  return useQuery({
    queryKey: inspectionKeys.list(query),
    queryFn: ({ signal }) => fetchInspections(query, signal),
    // Keep the old rows visible while the next page or filter loads.
    placeholderData: keepPreviousData,
    refetchInterval: ({ state }) =>
      state.data?.items.some((item) => item.status === 'processing')
        ? LIST_PROGRESS_INTERVAL_MS
        : false,
  })
}

export function useInspectionCounts() {
  return useQuery({
    queryKey: inspectionKeys.counts(),
    queryFn: ({ signal }) => fetchInspectionCounts(signal),
    refetchInterval: ({ state }) =>
      state.data && state.data.status.processing > 0 ? LIST_PROGRESS_INTERVAL_MS : false,
  })
}

export function useInspection(id: string) {
  return useQuery({
    queryKey: inspectionKeys.detail(id),
    queryFn: ({ signal }) => fetchInspection(id, signal),
    refetchInterval: ({ state }) =>
      state.data?.status === 'processing' ? PROGRESS_INTERVAL_MS : false,
  })
}
