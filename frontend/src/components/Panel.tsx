import { type ReactNode, useId } from 'react'

interface PanelProps {
  title: string
  action?: ReactNode
  children: ReactNode
}

/** A titled section with a border. */
export function Panel({ title, action, children }: PanelProps) {
  const headingId = useId()
  return (
    <section
      aria-labelledby={headingId}
      className="min-w-0 rounded border border-slate-300 bg-white p-6"
    >
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <h2 id={headingId} className="text-lg font-semibold">
          {title}
        </h2>
        {action}
      </div>
      {children}
    </section>
  )
}
