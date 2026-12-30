import type { InspectionFilters } from '../../api/inspections'
import {
  IMAGING_METHODS,
  isOneOf,
  REVIEW_STATUSES,
  STAGES,
  STATUSES,
  TARGETS,
} from '../../api/inspectionTypes'
import { checkBatchReference } from './batchReference'

export const PAGE_SIZE = 20
// The backend accepts an offset of at most 1,000,000.
const MAX_PAGE = 1_000_000 / PAGE_SIZE + 1

export interface ListLocation {
  filters: InspectionFilters
  page: number
}

/**
 * Read filters and page from the web address, which keeps them after a reload, in
 * bookmarks and for the Back button. Values that make no sense are ignored.
 */
export function readListLocation(params: URLSearchParams): ListLocation {
  const filters: InspectionFilters = {}
  const target = params.get('target')
  const imagingMethod = params.get('imaging_method')
  const stage = params.get('stage')
  const status = params.get('status')
  const reviewStatus = params.get('review_status')
  const batchReference = params.get('batch_reference')?.trim()

  if (isOneOf(TARGETS, target)) filters.target = target
  if (isOneOf(IMAGING_METHODS, imagingMethod)) filters.imaging_method = imagingMethod
  if (isOneOf(STAGES, stage)) filters.stage = stage
  if (isOneOf(STATUSES, status)) filters.status = status
  if (isOneOf(REVIEW_STATUSES, reviewStatus)) filters.review_status = reviewStatus
  if (batchReference && checkBatchReference(batchReference) === null) {
    filters.batch_reference = batchReference
  }

  const page = Number(params.get('page') ?? 1)
  const isValidPage = Number.isInteger(page) && page >= 1 && page <= MAX_PAGE
  return { filters, page: isValidPage ? page : 1 }
}

export function writeListLocation({ filters, page }: ListLocation): URLSearchParams {
  const params = new URLSearchParams()
  for (const [name, value] of Object.entries(filters)) {
    if (value) params.set(name, value)
  }
  if (page > 1) params.set('page', String(page))
  return params
}
