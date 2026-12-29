import type { ReactNode } from 'react'

/** Something that a person must know before trusting the content below it. */
export function Warning({ children }: { children: ReactNode }) {
  return (
    <p
      role="note"
      className="rounded border border-l-4 border-accent/60 border-l-accent bg-accent/10 px-4 py-3 text-sm font-medium text-ink"
    >
      {children}
    </p>
  )
}
