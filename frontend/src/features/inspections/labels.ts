import type { ImagingMethod, ReviewStatus, Stage, Status, Target } from '../../api/inspectionTypes'

export const TARGET_LABELS: Record<Target, string> = {
  steel_surface: 'Steel surface',
  weld: 'Weld',
  casting: 'Casting',
}

export const IMAGING_METHOD_LABELS: Record<ImagingMethod, string> = {
  visual: 'Visual',
  radiographic: 'Radiographic',
}

export const STAGE_LABELS: Record<Stage, string> = {
  incoming: 'Incoming',
  in_process: 'In-process',
  final: 'Final',
}

export const STATUS_LABELS: Record<Status, string> = {
  pending: 'Pending',
  processing: 'Processing',
  completed: 'Completed',
  failed: 'Failed',
}

export const REVIEW_STATUS_LABELS: Record<ReviewStatus, string> = {
  not_reviewed: 'Not reviewed',
  accepted: 'Accepted by a person',
  rejected: 'Rejected by a person',
  needs_follow_up: 'Needs follow-up',
}

/** The first part of the UUID is enough to recognize an inspection in a list. */
export const shortId = (id: string) => id.slice(0, 8)
