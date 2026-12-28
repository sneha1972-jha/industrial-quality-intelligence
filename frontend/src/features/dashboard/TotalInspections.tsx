import { Panel } from '../../components/Panel'
import { formatCount } from '../../format'
import { useQueryError } from '../../hooks/useQueryError'
import { useRecentInspections } from './useRecentInspections'

export function TotalInspections() {
  const query = useRecentInspections()
  const failure = useQueryError(query)
  // After a failed refresh the old number may be wrong, so do not show it as current.
  const total = failure ? undefined : query.data?.total

  return (
    <Panel title="Total inspections">
      <p className="text-4xl font-semibold tabular-nums">
        {total === undefined ? '–' : formatCount(total)}
      </p>
      <p className="mt-1 text-sm text-slate-600">
        {failure ? 'Not available' : total === undefined ? 'Loading…' : 'Stored in the database'}
      </p>
    </Panel>
  )
}
