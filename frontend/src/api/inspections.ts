import { apiBaseUrl } from '../config'
import { getJson, readResponse } from './client'
import {
  type ImagingMethod,
  type Inspection,
  type InspectionPage,
  isInspection,
  isInspectionPage,
  REVIEW_STATUSES,
  type ReviewStatus,
  STAGES,
  type Stage,
  type Status,
  STATUSES,
  type Target,
  TARGETS,
} from './inspectionTypes'

export interface InspectionFilters {
  target?: Target
  imaging_method?: ImagingMethod
  stage?: Stage
  status?: Status
  review_status?: ReviewStatus
  /** The backend finds exact matches only. */
  batch_reference?: string
}

export interface InspectionQuery extends InspectionFilters {
  limit: number
  offset: number
}

export function fetchInspections(
  query: InspectionQuery,
  signal: AbortSignal,
): Promise<InspectionPage> {
  const params = new URLSearchParams()
  for (const [name, value] of Object.entries(query)) {
    if (value !== undefined) params.set(name, String(value))
  }
  return getJson(`/api/v1/inspections?${params}`, isInspectionPage, { signal })
}

export function fetchInspection(id: string, signal: AbortSignal): Promise<Inspection> {
  return getJson(`/api/v1/inspections/${encodeURIComponent(id)}`, isInspection, { signal })
}

export function imageContentUrl(imageId: string): string {
  return `${apiBaseUrl}/api/v1/images/${encodeURIComponent(imageId)}/content`
}

/** The filter for completed analyses that still need a person. */
export const AWAITING_REVIEW = { status: 'completed', review_status: 'not_reviewed' } as const

export interface InspectionCounts {
  target: Record<Target, number>
  stage: Record<Stage, number>
  status: Record<Status, number>
  review_status: Record<ReviewStatus, number>
  /** Completed analyses that no person has decided about yet. */
  awaiting_review: number
}

/**
 * Count inspections per value. Every number is the `total` that the backend counted
 * for that filter, so it covers all inspections and not only those on one page.
 */
export async function fetchInspectionCounts(signal: AbortSignal): Promise<InspectionCounts> {
  async function countEach<T extends string>(
    filter: Exclude<keyof InspectionCounts, 'awaiting_review'>,
    values: readonly T[],
  ): Promise<Record<T, number>> {
    const counts = await Promise.all(
      values.map(async (value) => {
        const page = await fetchInspections({ [filter]: value, limit: 1, offset: 0 }, signal)
        return [value, page.total] as const
      }),
    )
    return Object.fromEntries(counts) as Record<T, number>
  }

  const [target, stage, status, review_status, awaiting] = await Promise.all([
    countEach('target', TARGETS),
    countEach('stage', STAGES),
    countEach('status', STATUSES),
    countEach('review_status', REVIEW_STATUSES),
    fetchInspections({ ...AWAITING_REVIEW, limit: 1, offset: 0 }, signal),
  ])
  return { target, stage, status, review_status, awaiting_review: awaiting.total }
}

export interface NewInspection {
  target: Target
  imaging_method: ImagingMethod
  stage: Stage
  batch_reference: string
  image: File
}

/**
 * Create an inspection with its image. `onProgress` receives a fraction from 0 to 1.
 *
 * This uses XMLHttpRequest because `fetch` cannot report upload progress.
 */
export function createInspection(
  inspection: NewInspection,
  onProgress: (fraction: number) => void,
): Promise<Inspection> {
  const form = new FormData()
  form.set('target', inspection.target)
  form.set('imaging_method', inspection.imaging_method)
  form.set('stage', inspection.stage)
  if (inspection.batch_reference) form.set('batch_reference', inspection.batch_reference)
  form.set('image', inspection.image)

  return new Promise((resolve, reject) => {
    const request = new XMLHttpRequest()
    request.upload.addEventListener('progress', (event) => {
      if (event.lengthComputable) onProgress(event.loaded / event.total)
    })
    request.addEventListener('load', () => {
      try {
        resolve(readResponse(request.status, request.responseText, isInspection))
      } catch (error) {
        reject(error)
      }
    })
    request.addEventListener('error', () => reject(new TypeError('The upload was interrupted')))
    request.open('POST', `${apiBaseUrl}/api/v1/inspections`)
    request.withCredentials = true
    request.send(form)
  })
}
