import type { ReactNode } from 'react'
import { Navigate, type RouteObject } from 'react-router'

import type { Permission } from './api/accounts'
import { AppShell } from './components/AppShell'
import { AccountGate, Allowed } from './features/auth/AccountGate'
import { useCan } from './features/auth/session'
import { AccountPage } from './pages/AccountPage'
import { AuditLogPage } from './pages/AuditLogPage'
import { CrashPage } from './pages/CrashPage'
import { DashboardPage } from './pages/DashboardPage'
import { InspectionDetailPage } from './pages/InspectionDetailPage'
import { InspectionListPage } from './pages/InspectionListPage'
import { NewInspectionPage } from './pages/NewInspectionPage'
import { NotFoundPage } from './pages/NotFoundPage'
import { UsersPage } from './pages/UsersPage'

/** Administrators without another role start with their own work. */
function HomePage() {
  return useCan('inspection:read') ? <DashboardPage /> : <Navigate to="/users" replace />
}

const only = (permission: Permission, page: ReactNode) => (
  <Allowed permission={permission}>{page}</Allowed>
)

export const routes: RouteObject[] = [
  {
    element: <AccountGate />,
    errorElement: <CrashPage />,
    children: [
      {
        element: <AppShell />,
        children: [
          { path: '/', element: <HomePage /> },
          { path: '/inspections', element: only('inspection:read', <InspectionListPage />) },
          { path: '/inspections/new', element: only('inspection:create', <NewInspectionPage />) },
          {
            path: '/inspections/:inspectionId',
            element: only('inspection:read', <InspectionDetailPage />),
          },
          { path: '/users', element: only('user:manage', <UsersPage />) },
          { path: '/audit-log', element: only('audit:read', <AuditLogPage />) },
          { path: '/account', element: <AccountPage /> },
          { path: '*', element: <NotFoundPage /> },
        ],
      },
    ],
  },
]
