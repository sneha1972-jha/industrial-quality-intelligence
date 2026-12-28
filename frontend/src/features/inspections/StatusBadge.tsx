import type { Status } from '../../api/inspectionTypes'
import { STATUS_LABELS } from './labels'

const COLORS: Record<Status, string> = {
  pending: 'border-amber-300 bg-amber-50 text-amber-900',
  processing: 'border-sky-300 bg-sky-50 text-sky-900',
  completed: 'border-emerald-300 bg-emerald-50 text-emerald-900',
  failed: 'border-red-300 bg-red-50 text-red-900',
}

export function StatusBadge({ status }: { status: Status }) {
  return (
    <span
      className={`inline-block rounded border px-2 py-0.5 text-xs font-medium whitespace-nowrap ${COLORS[status]}`}
    >
      {STATUS_LABELS[status]}
    </span>
  )
}
