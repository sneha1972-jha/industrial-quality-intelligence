import { ErrorState } from '../../components/ErrorState'
import { LoadingState } from '../../components/LoadingState'
import { Panel } from '../../components/Panel'
import { useQueryError } from '../../hooks/useQueryError'
import { STAGE_LABELS, STATUS_LABELS, TARGET_LABELS } from '../inspections/labels'
import { useInspectionCounts } from '../inspections/queries'
import { Breakdown } from './Breakdown'

/** Counts of all inspections, as reported by the backend. */
export function InspectionOverview() {
  const query = useInspectionCounts()
  const failure = useQueryError(query)

  return (
    <Panel title="Inspection breakdown">
      {failure ? (
        <ErrorState title="The inspection counts could not be loaded" {...failure} />
      ) : query.data ? (
        <div className="grid gap-8 md:grid-cols-3">
          <Breakdown
            title="By status"
            filter="status"
            labels={STATUS_LABELS}
            counts={query.data.status}
          />
          <Breakdown
            title="By target"
            filter="target"
            labels={TARGET_LABELS}
            counts={query.data.target}
          />
          <Breakdown
            title="By stage"
            filter="stage"
            labels={STAGE_LABELS}
            counts={query.data.stage}
          />
        </div>
      ) : (
        <LoadingState label="Loading inspection counts…" />
      )}
    </Panel>
  )
}
