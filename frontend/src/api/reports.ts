/** Reports. The backend checks the permission and records each one in the audit log. */
import { type AnalysisList, isAnalysisList } from './analyses'
import { isRecord, sendJson } from './client'
import { type Inspection, isDate, isInspection } from './inspectionTypes'
import { isReviewList, type ReviewList } from './reviews'

export interface Report {
  /** Changes with every new analysis and review. */
  reference: string
  created_at: string
  created_by: string
  inspection: Inspection
  analyses: AnalysisList
  reviews: ReviewList
}

const isReport = (value: unknown): value is Report =>
  isRecord(value) &&
  typeof value.reference === 'string' &&
  isDate(value.created_at) &&
  typeof value.created_by === 'string' &&
  isInspection(value.inspection) &&
  isAnalysisList(value.analyses) &&
  isReviewList(value.reviews)

const isExport = (value: unknown): value is { reference: string } =>
  isRecord(value) && typeof value.reference === 'string'

const path = (inspectionId: string) =>
  `/api/v1/inspections/${encodeURIComponent(inspectionId)}/reports`

export const createReport = (inspectionId: string) =>
  sendJson('POST', path(inspectionId), null, isReport)

/** Must succeed before printing, so that no export is missing in the audit log. */
export const recordExport = (inspectionId: string, reference: string) =>
  sendJson('POST', `${path(inspectionId)}/exports`, { reference }, isExport)
