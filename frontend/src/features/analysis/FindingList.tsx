import type { SucceededAnalysis } from '../../api/analyses'
import { FindingCrop } from './FindingCrop'
import { FindingFacts } from './FindingFacts'
import { findingName, formatScore } from './labels'

interface FindingListProps {
  analysis: SucceededAnalysis
  selectedId: string | null
  onSelect: (id: string) => void
}

/** One card with visual evidence for every finding. The selected one is marked on the image. */
export function FindingList({ analysis, selectedId, onSelect }: FindingListProps) {
  if (analysis.detections.length === 0) {
    return (
      <p className="rounded border border-critical/50 bg-critical/10 p-4 text-sm">
        The model reported nothing. That is no proof of defect-free material. A person must inspect
        the whole image.
      </p>
    )
  }
  return (
    <>
      <p className="mb-4 text-sm text-muted">
        A score sorts the findings. It is not a probability. Select a finding to mark it on the
        image.
      </p>
      <ol className="space-y-4">
        {analysis.detections.map((item) => (
          <li
            key={item.id}
            className={`min-w-0 overflow-hidden rounded border ${item.id === selectedId ? 'border-accent' : 'border-line'}`}
          >
            <button
              type="button"
              aria-label={findingName(item)}
              aria-pressed={item.id === selectedId}
              onClick={() => onSelect(item.id)}
              className="flex min-h-11 w-full items-center gap-3 border-b border-line bg-surface px-4 py-2 text-left text-sm hover:bg-raised focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-accent aria-pressed:bg-accent/10"
            >
              <span className="font-semibold text-muted tabular-nums">{item.position}</span>
              <span className="flex-1 font-medium">{item.class_label}</span>
              <span className="tabular-nums">{formatScore(item.confidence)}</span>
            </button>
            <section
              aria-label={`Details of finding ${item.position}`}
              className="grid items-start gap-x-6 gap-y-2 p-4 sm:grid-cols-2"
            >
              <FindingCrop item={item} analysis={analysis} />
              <FindingFacts item={item} />
            </section>
          </li>
        ))}
      </ol>
    </>
  )
}
