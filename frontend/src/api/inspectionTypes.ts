/** Types of the inspection API. They mirror backend/app/schemas/inspections.py. */
import { isRecord } from './client'

export const TARGETS = ['steel_surface', 'weld', 'casting'] as const
export const IMAGING_METHODS = ['visual', 'radiographic'] as const
export const STAGES = ['incoming', 'in_process', 'final'] as const
export const STATUSES = ['pending', 'processing', 'completed', 'failed'] as const
/** What a person decided. Only people change it. */
export const REVIEW_STATUSES = ['not_reviewed', 'accepted', 'rejected', 'needs_follow_up'] as const

export type Target = (typeof TARGETS)[number]
export type ImagingMethod = (typeof IMAGING_METHODS)[number]
export type Stage = (typeof STAGES)[number]
export type Status = (typeof STATUSES)[number]
export type ReviewStatus = (typeof REVIEW_STATUSES)[number]

export interface InspectionImage {
  id: string
  original_filename: string
  media_type: string
  byte_size: number
  width: number
  height: number
  sha256: string
  created_at: string
}

export interface Inspection {
  id: string
  target: Target
  imaging_method: ImagingMethod
  stage: Stage
  batch_reference: string | null
  status: Status
  review_status: ReviewStatus
  /** Null for inspections from the time before accounts existed */
  created_by: string | null
  created_at: string
  updated_at: string
  images: InspectionImage[]
}

export interface InspectionPage {
  items: Inspection[]
  total: number
  limit: number
  offset: number
}

export function isOneOf<T extends string>(allowed: readonly T[], value: unknown): value is T {
  return allowed.some((item) => item === value)
}

export function isDate(value: unknown): value is string {
  return typeof value === 'string' && !Number.isNaN(Date.parse(value))
}

function isImage(value: unknown): value is InspectionImage {
  return (
    isRecord(value) &&
    typeof value.id === 'string' &&
    typeof value.original_filename === 'string' &&
    typeof value.media_type === 'string' &&
    typeof value.byte_size === 'number' &&
    typeof value.width === 'number' &&
    typeof value.height === 'number' &&
    typeof value.sha256 === 'string' &&
    isDate(value.created_at)
  )
}

export function isInspection(value: unknown): value is Inspection {
  return (
    isRecord(value) &&
    typeof value.id === 'string' &&
    isOneOf(TARGETS, value.target) &&
    isOneOf(IMAGING_METHODS, value.imaging_method) &&
    isOneOf(STAGES, value.stage) &&
    (value.batch_reference === null || typeof value.batch_reference === 'string') &&
    isOneOf(STATUSES, value.status) &&
    isOneOf(REVIEW_STATUSES, value.review_status) &&
    (value.created_by === null || typeof value.created_by === 'string') &&
    isDate(value.created_at) &&
    isDate(value.updated_at) &&
    Array.isArray(value.images) &&
    value.images.every(isImage)
  )
}

export function isInspectionPage(value: unknown): value is InspectionPage {
  return (
    isRecord(value) &&
    Array.isArray(value.items) &&
    value.items.every(isInspection) &&
    typeof value.total === 'number' &&
    typeof value.limit === 'number' &&
    typeof value.offset === 'number'
  )
}
