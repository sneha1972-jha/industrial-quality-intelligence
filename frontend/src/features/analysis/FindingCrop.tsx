import { useState } from 'react'

import type { Detection, SucceededAnalysis } from '../../api/analyses'
import { imageContentUrl } from '../../api/inspections'
import { boxInCrop, cropAround, cropPosition } from './geometry'

interface FindingCropProps {
  item: Detection
  analysis: SucceededAnalysis
}

/** The enlarged area around one finding, cut out of the original image without changing it. */
export function FindingCrop({ item, analysis }: FindingCropProps) {
  const [problem, setProblem] = useState<string | null>(null)
  const image = { width: analysis.image_width, height: analysis.image_height }
  const crop = cropAround(item, image)

  if (problem) {
    return (
      <p role="alert" className="rounded border border-line bg-raised p-4 text-sm text-critical">
        {problem}
      </p>
    )
  }
  return (
    <div
      className="relative mx-auto overflow-hidden rounded border border-line bg-raised"
      style={{
        aspectRatio: `${crop.x2 - crop.x1} / ${crop.y2 - crop.y1}`,
        // Tall findings stay small enough to see them as a whole.
        width: `min(100%, ${(24 * (crop.x2 - crop.x1)) / (crop.y2 - crop.y1)}rem)`,
      }}
    >
      <img
        src={imageContentUrl(analysis.image_id)}
        alt={`Enlarged area of finding ${item.position}`}
        style={cropPosition(crop, image)}
        onLoad={({ currentTarget: { naturalWidth, naturalHeight } }) => {
          // A picture of the wrong place would be worse than none.
          if (naturalWidth !== image.width || naturalHeight !== image.height) {
            setProblem('The enlarged area cannot be shown, because the image has another size.')
          }
        }}
        onError={() => setProblem('The enlarged area could not be loaded.')}
        className="absolute max-w-none"
      />
      <div
        style={boxInCrop(item, crop)}
        className="absolute outline-2 outline-accent outline-dashed"
      />
    </div>
  )
}
