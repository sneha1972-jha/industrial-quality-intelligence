import { type ReactNode, useId } from 'react'

interface ReportSectionProps {
  title: string
  /** Who is responsible for the content: the model, the rule set or a person. */
  source?: string
  children: ReactNode
}

export function ReportSection({ title, source, children }: ReportSectionProps) {
  const headingId = useId()
  return (
    <section aria-labelledby={headingId} className="border-t border-line p-6 print:px-0 print:py-4">
      <div className="mb-4 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 print:break-after-avoid">
        <h3 id={headingId} className="text-lg font-semibold">
          {title}
        </h3>
        {source && (
          <p className="text-xs font-semibold tracking-wide text-accent uppercase">{source}</p>
        )}
      </div>
      {children}
    </section>
  )
}
