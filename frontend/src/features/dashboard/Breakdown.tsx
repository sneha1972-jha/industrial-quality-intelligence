import { Link } from 'react-router'

import { textLink } from '../../components/styles'
import { formatCount } from '../../format'

interface BreakdownProps<T extends string> {
  title: string
  /** Name of the list filter that each row opens. */
  filter: string
  labels: Record<T, string>
  counts: Record<T, number>
}

/** Counts per value, with bars that compare them. Every row opens the matching list. */
export function Breakdown<T extends string>({ title, filter, labels, counts }: BreakdownProps<T>) {
  const values = Object.keys(labels) as T[]
  const total = values.reduce((sum, value) => sum + counts[value], 0)

  return (
    <div>
      <h3 className="mb-3 text-sm font-semibold">{title}</h3>
      <ul className="space-y-3">
        {values.map((value) => (
          <li key={value}>
            <div className="flex justify-between gap-4 text-sm">
              <Link to={`/inspections?${filter}=${value}`} className={textLink}>
                {labels[value]}
              </Link>
              <span className="font-medium tabular-nums">{formatCount(counts[value])}</span>
            </div>
            <div aria-hidden="true" className="mt-1.5 h-1.5 rounded bg-slate-200">
              <div
                className="h-full rounded bg-sky-800"
                style={{ width: `${total === 0 ? 0 : (counts[value] / total) * 100}%` }}
              />
            </div>
          </li>
        ))}
      </ul>
    </div>
  )
}
