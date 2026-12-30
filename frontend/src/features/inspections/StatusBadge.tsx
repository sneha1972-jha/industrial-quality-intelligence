import type { ReviewStatus, Status } from '../../api/inspectionTypes'
import { REVIEW_STATUS_LABELS, STATUS_LABELS } from './labels'

const NEUTRAL = 'border-line-strong bg-raised text-ink'
const ACTIVE = 'border-accent/60 bg-accent/10 text-accent'
const GOOD = 'border-healthy/50 bg-healthy/10 text-healthy'
const BAD = 'border-critical/50 bg-critical/10 text-critical'

const STATUS_COLORS: Record<Status, string> = {
  pending: NEUTRAL,
  processing: ACTIVE,
  completed: GOOD,
  failed: BAD,
}

const REVIEW_COLORS: Record<ReviewStatus, string> = {
  not_reviewed: NEUTRAL,
  accepted: GOOD,
  rejected: BAD,
  needs_follow_up: ACTIVE,
}

export function Badge({ className, label }: { className: string; label: string }) {
  return (
    <span
      className={`inline-block rounded border px-2 py-0.5 text-xs font-medium whitespace-nowrap ${className}`}
    >
      {label}
    </span>
  )
}

/** Progress of the AI analysis. "Completed" says nothing about the quality of the part. */
export function StatusBadge({ status }: { status: Status }) {
  return <Badge className={STATUS_COLORS[status]} label={STATUS_LABELS[status]} />
}

/** What a person decided about the part. */
export function ReviewBadge({ status }: { status: ReviewStatus }) {
  return <Badge className={REVIEW_COLORS[status]} label={REVIEW_STATUS_LABELS[status]} />
}
