import { Link } from 'react-router'

import { EmptyState } from '../../components/EmptyState'
import { ErrorState } from '../../components/ErrorState'
import { LoadingState } from '../../components/LoadingState'
import { Panel } from '../../components/Panel'
import { textLink } from '../../components/styles'
import { useQueryError } from '../../hooks/useQueryError'
import { InspectionTable } from '../inspections/InspectionTable'
import { useRecentInspections } from './useRecentInspections'

export function RecentInspections() {
  const query = useRecentInspections()
  const failure = useQueryError(query)

  return (
    <Panel
      title="Recent inspections"
      action={
        <Link to="/inspections" className={`text-sm ${textLink}`}>
          View all inspections
        </Link>
      }
    >
      {failure ? (
        <ErrorState title="Recent inspections could not be loaded" {...failure} />
      ) : !query.data ? (
        <LoadingState label="Loading recent inspections…" />
      ) : query.data.items.length === 0 ? (
        <EmptyState title="No inspections yet">
          <Link to="/inspections/new" className={textLink}>
            Create the first inspection
          </Link>
        </EmptyState>
      ) : (
        <InspectionTable label="Recent inspections" inspections={query.data.items} />
      )}
    </Panel>
  )
}
