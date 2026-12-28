import { Link } from 'react-router'

import type { Inspection } from '../../api/inspectionTypes'
import { textLink } from '../../components/styles'
import { formatDateTime } from '../../format'
import { IMAGING_METHOD_LABELS, shortId, STAGE_LABELS, TARGET_LABELS } from './labels'
import { StatusBadge } from './StatusBadge'

const COLUMNS = [
  'Inspection ID',
  'Target',
  'Imaging method',
  'Stage',
  'Batch reference',
  'Status',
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
      className="overflow-x-auto rounded border border-slate-300 bg-white focus-visible:outline-2 focus-visible:outline-sky-700"
    >
      <table className="w-full text-left text-sm">
        <thead className="border-b border-slate-300 bg-slate-100 text-xs text-slate-700">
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
        <tbody className="divide-y divide-slate-200">
          {inspections.map((inspection) => (
            <tr key={inspection.id} className="hover:bg-slate-50">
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
                {inspection.batch_reference ?? <span className="text-slate-500">None</span>}
              </td>
              <td className="px-2 py-3 lg:px-4">
                <StatusBadge status={inspection.status} />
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
