import type { Analysis } from '../../api/analyses'
import { type Review, VERDICTS } from '../../api/reviews'
import { ErrorState } from '../../components/ErrorState'
import { LoadingState } from '../../components/LoadingState'
import { formatDateTimeWithZone } from '../../format'
import { useQueryError } from '../../hooks/useQueryError'
import { DECISION_RESULTS, reviewerOf, VERDICT_RESULTS } from './labels'
import { useReviews } from './queries'

interface ReviewHistoryProps {
  inspectionId: string
  analyses: Analysis[]
}

/** Every review, newest first. Reviews are never changed or removed. */
export function ReviewHistory({ inspectionId, analyses }: ReviewHistoryProps) {
  const query = useReviews(inspectionId)
  const failure = useQueryError(query)

  if (failure) return <ErrorState title="The review history could not be loaded" {...failure} />
  if (!query.data) return <LoadingState label="Loading review history…" />
  if (query.data.items.length === 0) {
    return <p className="text-sm text-muted">No person has reviewed this inspection yet.</p>
  }
  return <ReviewEntries reviews={query.data.items} analyses={analyses} />
}

export function ReviewEntries({ reviews, analyses }: { reviews: Review[]; analyses: Analysis[] }) {
  return (
    <ol className="divide-y divide-line">
      {reviews.map((review) => (
        <Entry
          key={review.id}
          review={review}
          analysis={analyses.find((item) => item.id === review.analysis_id)}
        />
      ))}
    </ol>
  )
}

/** Says what the decision was based on, because an analysis may have been replaced since. */
function basis(review: Review, analysis: Analysis | undefined): string {
  if (review.analysis_id === null) return 'Without an AI result'
  if (analysis?.status !== 'succeeded') return 'Based on an AI result'
  const model = `${analysis.model_name} ${analysis.model_version}`
  return analysis.model_kind === 'model'
    ? `Based on ${model}`
    : `Based on a test result, not a trained model (${model})`
}

function Entry({ review, analysis }: { review: Review; analysis: Analysis | undefined }) {
  const counts = VERDICTS.map((verdict) => ({
    verdict,
    count: review.findings.filter((item) => item.verdict === verdict).length,
  })).filter(({ count }) => count > 0)

  return (
    <li className="space-y-1 py-4 text-sm first:pt-0 last:pb-0">
      <p className="font-medium">{DECISION_RESULTS[review.decision]}</p>
      <p className="text-muted [overflow-wrap:anywhere]">
        {reviewerOf(review)},{' '}
        <time dateTime={review.created_at}>{formatDateTimeWithZone(review.created_at)}</time>
      </p>
      {counts.length > 0 && (
        <p>
          Findings:{' '}
          {counts.map(({ verdict, count }) => `${count} ${VERDICT_RESULTS[verdict]}`).join(', ')}
        </p>
      )}
      {review.notes && (
        <p className="[overflow-wrap:anywhere] whitespace-pre-line">{review.notes}</p>
      )}
      <p className="text-muted">{basis(review, analysis)}</p>
    </li>
  )
}
