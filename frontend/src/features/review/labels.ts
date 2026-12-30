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

/** Two people can have the same name, so the account belongs to it. */
export const reviewerName = (person: { full_name: string; username: string }) =>
  `${person.full_name} (${person.username})`

/** Old reviews have a name that somebody typed. It must never look like a verified one. */
export const reviewerOf = ({
  reviewer,
  reviewer_username,
}: {
  reviewer: string
  reviewer_username: string | null
}) =>
  reviewer_username === null
    ? `${reviewer} (typed name, not verified)`
    : reviewerName({ full_name: reviewer, username: reviewer_username })
