import type { Detection, SucceededAnalysis } from '../../api/analyses'
import type { Verdict } from '../../api/reviews'
import { FindingCrop } from '../analysis/FindingCrop'
import { FindingFacts } from '../analysis/FindingFacts'
import { VERDICT_RESULTS } from '../review/labels'

interface ReportFindingProps {
  item: Detection
  analysis: SucceededAnalysis
  /** What the newest review says about this finding. */
  verdict: Verdict | undefined
}

export function ReportFinding({ item, analysis, verdict }: ReportFindingProps) {
  return (
    <section
      aria-label={`Finding ${item.position}`}
      className="rounded border border-line p-4 print:break-inside-avoid"
    >
      <h4 className="mb-3 font-semibold">
        Finding {item.position}: {item.class_label}
      </h4>
      <div className="grid items-start gap-x-6 gap-y-2 sm:grid-cols-2">
        <FindingCrop item={item} analysis={analysis} />
        <FindingFacts item={item} />
      </div>
      <p className="mt-3 border-t border-line pt-3 text-sm">
        <span className="text-muted">Human verdict: </span>
        {verdict ? `finding ${VERDICT_RESULTS[verdict]}` : 'not given yet'}
      </p>
    </section>
  )
}
