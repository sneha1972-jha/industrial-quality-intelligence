import { Link } from 'react-router'

import type { Inspection } from '../../api/inspectionTypes'
import { textLink } from '../../components/styles'
import { formatDateTime } from '../../format'
import { IMAGING_METHOD_LABELS, shortId, STAGE_LABELS, TARGET_LABELS } from './labels'
import { ReviewBadge, StatusBadge } from './StatusBadge'

const COLUMNS = [
  'Inspection ID',
  'Target',
  'Imaging method',
  'Stage',
  'Batch reference',
  'Analysis',
  'Human review',
  'Created',
]

interface InspectionTableProps {
  label: string
  inspections: Inspection[]
}

export function InspectionTable({ label, inspections }: InspectionTableProps) {
  return (
    // Narrow screens scroll the table sideways. Focus lets the keyboard do that too.
    <div
      role="region"
      aria-label={label}
      tabIndex={0}
      className="overflow-x-auto rounded border border-line bg-surface focus-visible:outline-2 focus-visible:outline-accent"
    >
      <table className="w-full text-left text-sm">
        <thead className="border-b border-line bg-raised text-xs text-muted">
          <tr>
            {COLUMNS.map((column) => (
              <th
                key={column}
                scope="col"
                className="px-2 py-3 lg:px-4 font-semibold whitespace-nowrap"
              >
                {column}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {inspections.map((inspection) => (
            <tr key={inspection.id} className="hover:bg-raised">
              <th scope="row" className="px-2 py-3 lg:px-4 font-normal">
                <Link
                  to={`/inspections/${inspection.id}`}
                  title={inspection.id}
                  className={`font-mono ${textLink}`}
                >
                  {shortId(inspection.id)}
                </Link>
              </th>
              <td className="px-2 py-3 lg:px-4 whitespace-nowrap">
                {TARGET_LABELS[inspection.target]}
              </td>
              <td className="px-2 py-3 lg:px-4">
                {IMAGING_METHOD_LABELS[inspection.imaging_method]}
              </td>
              <td className="px-2 py-3 lg:px-4 whitespace-nowrap">
                {STAGE_LABELS[inspection.stage]}
              </td>
              <td className="max-w-56 min-w-24 px-2 py-3 lg:px-4 break-words">
                {inspection.batch_reference ?? <span className="text-muted">None</span>}
              </td>
              <td className="px-2 py-3 lg:px-4">
                <StatusBadge status={inspection.status} />
              </td>
              <td className="px-2 py-3 lg:px-4">
                <ReviewBadge status={inspection.review_status} />
              </td>
              <td className="px-2 py-3 lg:px-4 lg:whitespace-nowrap">
                <time dateTime={inspection.created_at}>
                  {formatDateTime(inspection.created_at)}
                </time>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
