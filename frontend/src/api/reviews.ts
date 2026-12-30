/** Decisions of people. The types mirror backend/app/schemas/reviews.py. */
import { getJson, isRecord, sendJson } from './client'
import { isDate, isOneOf } from './inspectionTypes'

export const DECISIONS = ['accepted', 'rejected', 'needs_follow_up'] as const
export const VERDICTS = ['confirmed', 'rejected', 'flagged'] as const

export type Decision = (typeof DECISIONS)[number]
export type Verdict = (typeof VERDICTS)[number]

export interface Finding {
  detection_id: string
  verdict: Verdict
}

export interface NewReview {
  /** The result that the person saw, or null if there is none. */
  analysis_id: string | null
  decision: Decision
  notes: string | null
  findings: Finding[]
}

export interface Review extends NewReview {
  id: string
  /** The name at the time of the review */
  reviewer: string
  /** The account of the reviewer. Null for old reviews, whose name was typed and not verified. */
  reviewer_username: string | null
  created_at: string
}

export interface ReviewList {
  /** Newest first */
  items: Review[]
}

function isReview(value: unknown): value is Review {
  return (
    isRecord(value) &&
    typeof value.id === 'string' &&
    (value.analysis_id === null || typeof value.analysis_id === 'string') &&
    typeof value.reviewer === 'string' &&
    (value.reviewer_username === null || typeof value.reviewer_username === 'string') &&
    isOneOf(DECISIONS, value.decision) &&
    (value.notes === null || typeof value.notes === 'string') &&
    isDate(value.created_at) &&
    Array.isArray(value.findings) &&
    value.findings.every(
      (item) =>
        isRecord(item) && typeof item.detection_id === 'string' && isOneOf(VERDICTS, item.verdict),
    )
  )
}

export function isReviewList(value: unknown): value is ReviewList {
  return isRecord(value) && Array.isArray(value.items) && value.items.every(isReview)
}

const path = (inspectionId: string) =>
  `/api/v1/inspections/${encodeURIComponent(inspectionId)}/reviews`

export function fetchReviews(inspectionId: string, signal: AbortSignal): Promise<ReviewList> {
  return getJson(path(inspectionId), isReviewList, { signal })
}

/** Add a review. Sending the same `requestId` again does not add a second one. */
export function createReview(
  inspectionId: string,
  requestId: string,
  review: NewReview,
): Promise<Review> {
  return sendJson('POST', path(inspectionId), { request_id: requestId, ...review }, isReview)
}
