import type { SucceededAnalysis } from '../../api/analyses'
import { area, boxPosition } from './geometry'
import { findingName, formatScore } from './labels'

interface FindingOverlayProps {
  analysis: SucceededAnalysis
  selectedId: string | null
  /** Without it, the boxes are only a picture, for example in a report. */
  onSelect?: (id: string) => void
}

/** Boxes over the image. The parent must have exactly the size of the displayed image. */
export function FindingOverlay({ analysis, selectedId, onSelect }: FindingOverlayProps) {
  const image = { width: analysis.image_width, height: analysis.image_height }
  // Small boxes come last and therefore lie on top, so that they can always be selected.
  const largestFirst = analysis.detections.toSorted((a, b) => area(b) - area(a))

  return (
    <div role="group" aria-label="Findings on the image" className="absolute inset-0">
      {largestFirst.map((item) => {
        const isSelected = item.id === selectedId
        const color = isSelected ? 'border-ink' : 'border-accent'
        const labelColor = isSelected ? 'z-1 bg-ink text-canvas' : 'bg-accent text-on-accent'
        // Near the top edge there is no space above the box, near the right edge none beside it.
        const vertical = item.y1 / image.height < 0.12 ? 'top-0' : 'bottom-full'
        const horizontal = item.x1 / image.width > 0.6 ? '-right-0.5' : '-left-0.5'
        const style = boxPosition(item, image)
        const frame = `absolute border-2 shadow-[0_0_0_1px_#000,inset_0_0_0_1px_#000] ${color}`
        const label = (
          <span
            className={`absolute px-1.5 py-0.5 text-xs font-medium whitespace-nowrap ${vertical} ${horizontal} ${labelColor}`}
          >
            {item.position} · {item.class_label} {formatScore(item.confidence)}
          </span>
        )
        if (!onSelect) {
          return (
            <div key={item.id} style={style} className={frame}>
              {label}
            </div>
          )
        }
        return (
          <button
            key={item.id}
            type="button"
            aria-label={findingName(item)}
            aria-pressed={isSelected}
            onClick={() => onSelect(item.id)}
            style={style}
            className={`${frame} hover:bg-accent/10 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink`}
          >
            {label}
          </button>
        )
      })}
    </div>
  )
}
