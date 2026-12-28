import { Link, useSearchParams } from 'react-router'

import type { InspectionFilters } from '../api/inspections'
import { EmptyState } from '../components/EmptyState'
import { ErrorState } from '../components/ErrorState'
import { LoadingState } from '../components/LoadingState'
import { PageHeader } from '../components/PageHeader'
import { primaryButton, secondaryButton, textLink } from '../components/styles'
import { FilterBar } from '../features/inspections/FilterBar'
import { InspectionTable } from '../features/inspections/InspectionTable'
import {
  PAGE_SIZE,
  readListLocation,
  writeListLocation,
} from '../features/inspections/listLocation'
import { Pagination } from '../features/inspections/Pagination'
import { useInspectionList } from '../features/inspections/queries'
import { formatCount } from '../format'
import { useQueryError } from '../hooks/useQueryError'

export function InspectionListPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const { filters, page } = readListLocation(searchParams)

  // A changed filter has different results, so it starts at the first page.
  const applyFilters = (changed: InspectionFilters) =>
    setSearchParams(writeListLocation({ filters: changed, page: 1 }))
  const openPage = (newPage: number) =>
    setSearchParams(writeListLocation({ filters, page: newPage }))

  return (
    <>
      <PageHeader
        title="Inspections"
        description="Newest first"
        action={
          <Link to="/inspections/new" className={primaryButton}>
            New inspection
          </Link>
        }
      />
      <FilterBar filters={filters} onChange={applyFilters} />
      <Results filters={filters} page={page} onOpenPage={openPage} />
    </>
  )
}

interface ResultsProps {
  filters: InspectionFilters
  page: number
  onOpenPage: (page: number) => void
}

function Results({ filters, page, onOpenPage }: ResultsProps) {
  const query = useInspectionList({ ...filters, limit: PAGE_SIZE, offset: (page - 1) * PAGE_SIZE })
  const failure = useQueryError(query)

  if (failure) {
    return <ErrorState title="The inspections could not be loaded" {...failure} />
  }
  if (!query.data) {
    return <LoadingState label="Loading inspections…" />
  }

  const { items, total } = query.data
  if (total === 0) {
    return Object.values(filters).some(Boolean) ? (
      <EmptyState title="No inspections match these filters">
        Change or clear the filters to see other inspections.
      </EmptyState>
    ) : (
      <EmptyState title="No inspections yet">
        <Link to="/inspections/new" className={textLink}>
          Create the first inspection
        </Link>
      </EmptyState>
    )
  }
  if (items.length === 0) {
    return (
      <EmptyState title="This page does not exist">
        <button type="button" onClick={() => onOpenPage(1)} className={secondaryButton}>
          Go to the first page
        </button>
      </EmptyState>
    )
  }

  return (
    <div
      aria-busy={query.isPlaceholderData}
      className={query.isPlaceholderData ? 'opacity-60' : undefined}
    >
      <p role="status" className="mb-2 text-sm text-slate-600">
        {query.isPlaceholderData
          ? 'Updating…'
          : `${formatCount(total)} ${total === 1 ? 'inspection' : 'inspections'} found`}
      </p>
      <InspectionTable label="Inspections" inspections={items} />
      <Pagination page={page} pageSize={PAGE_SIZE} total={total} onChange={onOpenPage} />
    </div>
  )
}
