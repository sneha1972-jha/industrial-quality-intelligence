import type { ReactNode } from 'react'

/** Names and values, such as "Target: Weld". */
export function FactList({ children }: { children: ReactNode }) {
  return <dl className="divide-y divide-slate-200 text-sm">{children}</dl>
}

export function Fact({ name, children }: { name: string; children: ReactNode }) {
  return (
    <div className="grid gap-1 py-3 sm:grid-cols-[9rem_1fr] sm:gap-4">
      <dt className="text-slate-600">{name}</dt>
      <dd className="font-medium [overflow-wrap:anywhere]">{children}</dd>
    </div>
  )
}
