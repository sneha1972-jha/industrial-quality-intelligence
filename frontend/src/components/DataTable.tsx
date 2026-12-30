import type { ReactNode } from 'react'

interface DataTableProps {
  label: string
  columns: readonly string[]
  /** The rows */
  children: ReactNode
}

export function DataTable({ label, columns, children }: DataTableProps) {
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
            {columns.map((column) => (
              <th key={column} scope="col" className="px-4 py-3 font-semibold whitespace-nowrap">
                {column}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-line">{children}</tbody>
      </table>
    </div>
  )
}
