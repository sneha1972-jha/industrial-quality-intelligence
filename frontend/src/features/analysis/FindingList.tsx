import type { Detection, SucceededAnalysis } from '../../api/analyses'
import { imageContentUrl } from '../../api/inspections'
import { formatCount } from '../../format'
import { Fact, FactList } from '../inspections/FactList'
import { cropAround, cropPosition } from './geometry'
import { findingName, formatScore } from './labels'

interface FindingListProps {
  analysis: SucceededAnalysis
  selectedId: string | null
  onSelect: (id: string) => void
}

/** All findings, and one of them in detail. */
export function FindingList({ analysis, selectedId, onSelect }: FindingListProps) {
  const selected = analysis.detections.find((item) => item.id === selectedId)

  return (
    <div className="grid items-start gap-6 md:grid-cols-2">
      <ol className="space-y-2">
        {analysis.detections.map((item) => (
          <li key={item.id}>
            <button
              type="button"
              aria-label={findingName(item)}
              aria-pressed={item.id === selectedId}
              onClick={() => onSelect(item.id)}
              className="flex min-h-11 w-full items-center gap-3 rounded border border-line bg-surface px-3 py-2 text-left text-sm hover:bg-raised focus-visible:outline-2 focus-visible:outline-accent aria-pressed:border-accent aria-pressed:bg-accent/10"
            >
              <span className="font-semibold tabular-nums text-muted">{item.position}</span>
              <span className="flex-1 font-medium">{item.class_label}</span>
              <span className="tabular-nums">{formatScore(item.confidence)}</span>
            </button>
          </li>
        ))}
      </ol>
      {selected ? (
        <FindingDetail key={selected.id} item={selected} analysis={analysis} />
      ) : (
        <p className="text-sm text-muted">Select a finding to see it enlarged.</p>
      )}
    </div>
  )
}

function FindingDetail({ item, analysis }: { item: Detection; analysis: SucceededAnalysis }) {
  const image = { width: analysis.image_width, height: analysis.image_height }
  const crop = cropAround(item, image)
  const pixels = (value: number) => formatCount(Math.round(value))

  return (
    <section aria-label={`Details of finding ${item.position}`}>
      <div
        className="relative w-full overflow-hidden rounded border border-line bg-raised"
        style={{ aspectRatio: `${crop.x2 - crop.x1} / ${crop.y2 - crop.y1}` }}
      >
        <img
          src={imageContentUrl(analysis.image_id)}
          alt={`Enlarged area of finding ${item.position}`}
          style={cropPosition(crop, image)}
          className="absolute max-w-none"
        />
      </div>
      <FactList>
        <Fact name="Defect class">{item.class_label}</Fact>
        <Fact name="Dataset name">
          {item.class_name} (ID {item.class_id})
        </Fact>
        <Fact name="Confidence score">{formatScore(item.confidence)}</Fact>
        <Fact name="Position">
          {pixels(item.x1)} px from the left, {pixels(item.y1)} px from the top
        </Fact>
        <Fact name="Size">
          {pixels(item.x2 - item.x1)} × {pixels(item.y2 - item.y1)} px
        </Fact>
      </FactList>
    </section>
  )
}
