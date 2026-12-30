import { Link } from 'react-router'

import { AWAITING_REVIEW, type InspectionCounts } from '../../api/inspections'
import { STATUSES, type Status } from '../../api/inspectionTypes'
import { formatCount } from '../../format'
import { STATUS_LABELS } from '../inspections/labels'

const COLORS: Record<Status, string> = {
  pending: 'border-t-line-strong',
  processing: 'border-t-accent',
  completed: 'border-t-healthy',
  failed: 'border-t-critical',
}

/** Where the inspections are in the process. Every tile opens the matching list. */
export function StatusTiles({ counts }: { counts: InspectionCounts }) {
  return (
    <ul className="grid grid-cols-2 gap-3 md:grid-cols-5">
      {STATUSES.map((status) => (
        <Tile
          key={status}
          to={`/inspections?status=${status}`}
          label={STATUS_LABELS[status]}
          count={counts.status[status]}
          color={COLORS[status]}
        />
      ))}
      <Tile
        to={`/inspections?${new URLSearchParams(AWAITING_REVIEW)}`}
        label="Awaiting review"
        count={counts.awaiting_review}
        color="border-t-accent"
      />
    </ul>
  )
}

interface TileProps {
  to: string
  label: string
  count: number
  color: string
}

function Tile({ to, label, count, color }: TileProps) {
  return (
    <li
      className={`relative rounded border border-t-4 border-line bg-canvas p-4 hover:bg-raised ${color}`}
    >
      <Link
        to={to}
        // The link covers the whole tile, but only its label is read aloud.
        className="text-sm font-medium after:absolute after:inset-0 focus-visible:outline-none focus-visible:after:outline-2 focus-visible:after:outline-accent"
      >
        {label}
      </Link>
      <p className="mt-1 text-3xl font-semibold tabular-nums">{formatCount(count)}</p>
    </li>
  )
}
