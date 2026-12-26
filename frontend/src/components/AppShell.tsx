import type { ReactNode } from 'react'

/** Page frame shared by every screen. */
export function AppShell({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="bg-slate-900 text-white">
        <div className="mx-auto flex max-w-5xl flex-wrap items-baseline gap-x-4 px-6 py-4">
          <span className="text-lg font-semibold">IQIP</span>
          <span className="text-sm text-slate-300">Industrial Quality Intelligence Platform</span>
        </div>
      </header>
      <main className="mx-auto max-w-5xl px-6 py-10">{children}</main>
    </div>
  )
}
