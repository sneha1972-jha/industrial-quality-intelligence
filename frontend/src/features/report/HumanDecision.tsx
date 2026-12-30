import type { Analysis } from '../../api/analyses'
import type { Review } from '../../api/reviews'
import { formatDateTimeWithZone } from '../../format'
import { Fact, FactList } from '../inspections/FactList'
import { DECISION_RESULTS } from '../review/labels'
import { ReviewEntries } from '../review/ReviewHistory'

interface HumanDecisionProps {
  /** Newest first */
  reviews: Review[]
  analyses: Analysis[]
  /** The result that this report shows */
  analysisId: string | null
}

export function HumanDecision({ reviews, analyses, analysisId }: HumanDecisionProps) {
  const [latest] = reviews
  return (
    <div className="space-y-6 text-sm">
      {latest ? (
        <>
          <FactList>
            <Fact name="Current decision">{DECISION_RESULTS[latest.decision]}</Fact>
            <Fact name="Reviewer">{latest.reviewer} (typed name, not verified)</Fact>
            <Fact name="Reviewed">{formatDateTimeWithZone(latest.created_at)}</Fact>
          </FactList>
          {latest.analysis_id !== analysisId && (
            <p role="note" className="font-medium text-critical">
              This decision was not based on the AI result in this report. A new review is needed.
            </p>
          )}
          <div>
            <h4 className="mb-3 font-semibold">Complete review history, newest first</h4>
            <ReviewEntries reviews={reviews} analyses={analyses} />
          </div>
        </>
      ) : (
        <p className="font-medium">
          No person has decided yet. The inspection is open until a qualified person reviews it.
        </p>
      )}
      <div className="hidden grid-cols-3 gap-6 pt-10 print:grid print:break-inside-avoid">
        {['Responsible reviewer', 'Date', 'Signature'].map((label) => (
          <p key={label} className="border-t border-line-strong pt-1 text-xs text-muted">
            {label}
          </p>
        ))}
      </div>
    </div>
  )
}
