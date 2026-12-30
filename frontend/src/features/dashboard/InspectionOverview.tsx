import { ErrorState } from '../../components/ErrorState'
import { LoadingState } from '../../components/LoadingState'
import { Panel } from '../../components/Panel'
import { useQueryError } from '../../hooks/useQueryError'
import { REVIEW_STATUS_LABELS, STAGE_LABELS, TARGET_LABELS } from '../inspections/labels'
import { useInspectionCounts } from '../inspections/queries'
import { Breakdown } from './Breakdown'
import { StatusTiles } from './StatusTiles'

/** Counts of all inspections, as reported by the backend. */
export function InspectionOverview() {
  const query = useInspectionCounts()
  const failure = useQueryError(query)

  return (
    <Panel title="Inspection breakdown">
      {failure ? (
        <ErrorState title="The inspection counts could not be loaded" {...failure} />
      ) : query.data ? (
        <div className="grid gap-8">
          <StatusTiles counts={query.data} />
          <div className="grid gap-8 md:grid-cols-3">
            <Breakdown
              title="By human review"
              filter="review_status"
              labels={REVIEW_STATUS_LABELS}
              counts={query.data.review_status}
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
        </div>
      ) : (
        <LoadingState label="Loading inspection counts…" />
      )}
    </Panel>
  )
}
