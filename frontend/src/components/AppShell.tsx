import { useEffect, useRef } from 'react'
import { NavLink, Outlet, ScrollRestoration, useLocation } from 'react-router'

const NAVIGATION = [
  { to: '/', label: 'Dashboard', end: true },
  { to: '/inspections', label: 'Inspections', end: false },
]

/** Page frame shared by every screen. */
export function AppShell() {
  const { pathname } = useLocation()
  const main = useRef<HTMLElement>(null)
  const previousPath = useRef(pathname)

  // Without a full page load, screen readers and keyboards would stay at the old position.
  useEffect(() => {
    if (previousPath.current !== pathname) {
      previousPath.current = pathname
      main.current?.focus({ preventScroll: true })
    }
  }, [pathname])

  return (
    <div className="min-h-screen print:min-h-0 bg-canvas text-ink">
      <a
        href="#main"
        className="sr-only rounded bg-surface px-4 py-2 font-medium text-ink focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-10"
      >
        Skip to content
      </a>
      <header className="print:hidden border-b border-line bg-surface">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-x-8 px-6">
          <div className="flex flex-wrap items-baseline gap-x-4 py-4">
            <span className="border-l-4 border-accent pl-2 text-lg font-semibold">IQIP</span>
            <span className="text-sm text-muted">Industrial Quality Intelligence Platform</span>
          </div>
          <nav aria-label="Main" className="flex gap-1">
            {NAVIGATION.map(({ to, label, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                className="border-b-2 border-transparent px-3 py-4 text-sm font-medium text-muted hover:text-ink focus-visible:outline-2 focus-visible:-outline-offset-4 focus-visible:outline-ink aria-[current=page]:border-accent aria-[current=page]:text-ink"
              >
                {label}
              </NavLink>
            ))}
          </nav>
        </div>
      </header>
      <main
        id="main"
        ref={main}
        tabIndex={-1}
        className="mx-auto max-w-7xl px-6 py-8 outline-none print:p-0"
      >
        <Outlet />
      </main>
      <ScrollRestoration />
    </div>
  )
}
