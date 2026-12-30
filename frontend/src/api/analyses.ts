/** AI analyses. The types mirror backend/app/schemas/analyses.py. */
import { getJson, isRecord, sendJson } from './client'
import { isDate, isOneOf } from './inspectionTypes'

export const ANALYSIS_STATUSES = ['running', 'succeeded', 'failed'] as const
/** Only "model" is a real, trained model. */
export const MODEL_KINDS = ['model', 'smoke_test', 'mock'] as const

export type AnalysisStatus = (typeof ANALYSIS_STATUSES)[number]
export type ModelKind = (typeof MODEL_KINDS)[number]

/** One possible defect. The box is in pixels of the upright original image. */
export interface Detection {
  id: string
  position: number
  class_id: number
  class_name: string
  class_label: string
  /** From 0 to 1. A score for sorting, not a probability. */
  confidence: number
  x1: number
  y1: number
  x2: number
  y2: number
}

interface AnalysisBase {
  id: string
  image_id: string
  created_at: string
}

export interface RunningAnalysis extends AnalysisBase {
  status: 'running'
}

export interface FailedAnalysis extends AnalysisBase {
  status: 'failed'
  finished_at: string
  error_code: string
}

export interface SucceededAnalysis extends AnalysisBase {
  status: 'succeeded'
  finished_at: string
  model_kind: ModelKind
  model_name: string
  model_version: string
  model_sha256: string
  schema_version: string
  confidence_threshold: number
  image_width: number
  image_height: number
  detections: Detection[]
}

export type Analysis = RunningAnalysis | FailedAnalysis | SucceededAnalysis

export interface AnalysisList {
  supported: boolean
  can_start: boolean
  /** Newest first */
  items: Analysis[]
}

function isDetection(value: unknown): value is Detection {
  return (
    isRecord(value) &&
    [value.id, value.class_name, value.class_label].every((item) => typeof item === 'string') &&
    [
      value.position,
      value.class_id,
      value.confidence,
      value.x1,
      value.y1,
      value.x2,
      value.y2,
    ].every(Number.isFinite)
  )
}

export function isAnalysis(value: unknown): value is Analysis {
  if (
    !isRecord(value) ||
    typeof value.id !== 'string' ||
    typeof value.image_id !== 'string' ||
    !isDate(value.created_at) ||
    !isOneOf(ANALYSIS_STATUSES, value.status)
  ) {
    return false
  }
  if (value.status === 'running') return true
  if (value.status === 'failed') {
    return isDate(value.finished_at) && typeof value.error_code === 'string'
  }
  return (
    isDate(value.finished_at) &&
    isOneOf(MODEL_KINDS, value.model_kind) &&
    [value.model_name, value.model_version, value.model_sha256, value.schema_version].every(
      (item) => typeof item === 'string',
    ) &&
    [value.confidence_threshold, value.image_width, value.image_height].every(Number.isFinite) &&
    Array.isArray(value.detections) &&
    value.detections.every(isDetection)
  )
}

export function isAnalysisList(value: unknown): value is AnalysisList {
  return (
    isRecord(value) &&
    typeof value.supported === 'boolean' &&
    typeof value.can_start === 'boolean' &&
    Array.isArray(value.items) &&
    value.items.every(isAnalysis)
  )
}

const path = (inspectionId: string) =>
  `/api/v1/inspections/${encodeURIComponent(inspectionId)}/analyses`

export function fetchAnalyses(inspectionId: string, signal: AbortSignal): Promise<AnalysisList> {
  return getJson(path(inspectionId), isAnalysisList, { signal })
}

/** Start an analysis. A mock or smoke test result is only replaced if it is named. */
export function startAnalysis(inspectionId: string, replaces: string | null): Promise<Analysis> {
  return sendJson('POST', path(inspectionId), { replaces_analysis_id: replaces }, isAnalysis)
}
