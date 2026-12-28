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
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <a
        href="#main"
        className="sr-only rounded bg-white px-4 py-2 font-medium text-slate-900 focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus:z-10"
      >
        Skip to content
      </a>
      <header className="bg-slate-900 text-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-x-8 px-6">
          <div className="flex flex-wrap items-baseline gap-x-4 py-4">
            <span className="text-lg font-semibold">IQIP</span>
            <span className="text-sm text-slate-300">Industrial Quality Intelligence Platform</span>
          </div>
          <nav aria-label="Main" className="flex gap-1">
            {NAVIGATION.map(({ to, label, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                className="border-b-2 border-transparent px-3 py-4 text-sm font-medium text-slate-300 hover:text-white focus-visible:outline-2 focus-visible:-outline-offset-4 focus-visible:outline-white aria-[current=page]:border-sky-400 aria-[current=page]:text-white"
              >
                {label}
              </NavLink>
            ))}
          </nav>
        </div>
      </header>
      <main id="main" ref={main} tabIndex={-1} className="mx-auto max-w-7xl px-6 py-8 outline-none">
        <Outlet />
      </main>
      <ScrollRestoration />
    </div>
  )
}
