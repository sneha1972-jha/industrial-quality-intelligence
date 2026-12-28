import type { RouteObject } from 'react-router'

import { AppShell } from './components/AppShell'
import { CrashPage } from './pages/CrashPage'
import { DashboardPage } from './pages/DashboardPage'
import { InspectionDetailPage } from './pages/InspectionDetailPage'
import { InspectionListPage } from './pages/InspectionListPage'
import { NewInspectionPage } from './pages/NewInspectionPage'
import { NotFoundPage } from './pages/NotFoundPage'

export const routes: RouteObject[] = [
  {
    element: <AppShell />,
    errorElement: <CrashPage />,
    children: [
      { path: '/', element: <DashboardPage /> },
      { path: '/inspections', element: <InspectionListPage /> },
      { path: '/inspections/new', element: <NewInspectionPage /> },
      { path: '/inspections/:inspectionId', element: <InspectionDetailPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]
