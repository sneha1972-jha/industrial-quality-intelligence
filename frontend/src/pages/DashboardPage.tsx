import { Link } from 'react-router'

import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { primaryButton } from '../components/styles'
import { InspectionOverview } from '../features/dashboard/InspectionOverview'
import { RecentInspections } from '../features/dashboard/RecentInspections'
import { TotalInspections } from '../features/dashboard/TotalInspections'
import { DatabaseStatus } from '../features/health/DatabaseStatus'
import { HealthStatus } from '../features/health/HealthStatus'
import { InferenceStatus } from '../features/health/InferenceStatus'

export function DashboardPage() {
  return (
    <>
      <PageHeader
        title="Dashboard"
        description="Quality inspections of steel surfaces, welds and castings"
        action={
          <Link to="/inspections/new" className={primaryButton}>
            New inspection
          </Link>
        }
      />
      <div className="grid gap-6">
        <div className="grid gap-6 lg:grid-cols-3">
          <TotalInspections />
          <div className="*:h-full lg:col-span-2">
            <Panel title="System status">
              <div className="grid gap-6 md:grid-cols-3">
                <HealthStatus />
                <DatabaseStatus />
                <InferenceStatus />
              </div>
            </Panel>
          </div>
        </div>
        <InspectionOverview />
        <RecentInspections />
      </div>
    </>
  )
}
