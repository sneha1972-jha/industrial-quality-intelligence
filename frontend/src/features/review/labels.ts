import type { Decision, Verdict } from '../../api/reviews'

export const DECISION_LABELS: Record<Decision, string> = {
  accepted: 'Accept part',
  rejected: 'Reject part',
  needs_follow_up: 'Needs follow-up',
}

export const DECISION_RESULTS: Record<Decision, string> = {
  accepted: 'Part accepted',
  rejected: 'Part rejected',
  needs_follow_up: 'Needs follow-up',
}

export const VERDICT_LABELS: Record<Verdict, string> = {
  confirmed: 'Accept',
  rejected: 'Reject',
  flagged: 'Flag',
}

export const VERDICT_RESULTS: Record<Verdict, string> = {
  confirmed: 'accepted',
  rejected: 'rejected',
  flagged: 'flagged',
}
