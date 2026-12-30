import type { Detection } from '../../api/analyses'
import { formatCount } from '../../format'
import { Fact, FactList } from '../inspections/FactList'
import { formatScore } from './labels'

const pixels = (value: number) => formatCount(Math.round(value))

/** Everything the model reported about one finding, in pixels of the original image. */
export function FindingFacts({ item }: { item: Detection }) {
  return (
    <FactList>
      <Fact name="Defect class">{item.class_label}</Fact>
      <Fact name="Dataset name">
        {item.class_name} (ID {item.class_id})
      </Fact>
      <Fact name="Confidence score">{formatScore(item.confidence)}</Fact>
      <Fact name="Bounding box">
        <span className="whitespace-nowrap">
          x {pixels(item.x1)} to {pixels(item.x2)},
        </span>{' '}
        <span className="whitespace-nowrap">
          y {pixels(item.y1)} to {pixels(item.y2)} px
        </span>
      </Fact>
      <Fact name="Size">
        {pixels(item.x2 - item.x1)} × {pixels(item.y2 - item.y1)} px
      </Fact>
    </FactList>
  )
}
