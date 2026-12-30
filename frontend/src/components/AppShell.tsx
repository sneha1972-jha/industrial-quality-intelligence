import { useEffect, useRef } from 'react'
import { NavLink, Outlet, ScrollRestoration, useLocation } from 'react-router'

import type { Permission } from '../api/accounts'
import { errorMessage } from '../api/errorMessage'
import { useAccount, useLogout } from '../features/auth/session'
import { useNotify } from './notifications'

const NAVIGATION: { to: string; label: string; end: boolean; permission: Permission }[] = [
  { to: '/', label: 'Dashboard', end: true, permission: 'inspection:read' },
  { to: '/inspections', label: 'Inspections', end: false, permission: 'inspection:read' },
  { to: '/users', label: 'Users', end: false, permission: 'user:manage' },
  { to: '/audit-log', label: 'Audit log', end: false, permission: 'audit:read' },
]

const navigationLink =
  'border-b-2 border-transparent px-3 py-4 text-sm font-medium text-muted hover:text-ink focus-visible:outline-2 focus-visible:-outline-offset-4 focus-visible:outline-ink aria-[current=page]:border-accent aria-[current=page]:text-ink'

/** Page frame shared by every screen. */
export function AppShell() {
  const { pathname } = useLocation()
  const { permissions } = useAccount()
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
          <div className="flex flex-wrap items-center gap-x-6">
            <nav aria-label="Main" className="flex flex-wrap gap-1">
              {NAVIGATION.filter(({ permission }) => permissions.includes(permission)).map(
                ({ to, label, end }) => (
                  <NavLink key={to} to={to} end={end} className={navigationLink}>
                    {label}
                  </NavLink>
                ),
              )}
            </nav>
            <AccountMenu />
          </div>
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

function AccountMenu() {
  const account = useAccount()
  const logout = useLogout()
  const notify = useNotify()
  return (
    <div className="flex items-center gap-1 sm:border-l sm:border-line sm:pl-3">
      <NavLink to="/account" title="My account" className={`max-w-48 truncate ${navigationLink}`}>
        {account.full_name}
      </NavLink>
      <button
        type="button"
        aria-disabled={logout.isPending}
        onClick={() =>
          !logout.isPending &&
          logout.mutate(undefined, {
            onError: (error) => notify('error', `You are still logged in. ${errorMessage(error)}`),
          })
        }
        className={`cursor-pointer ${navigationLink}`}
      >
        Log out
      </button>
    </div>
  )
}
