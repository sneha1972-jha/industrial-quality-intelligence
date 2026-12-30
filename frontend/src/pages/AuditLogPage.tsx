import { useInfiniteQuery } from '@tanstack/react-query'
import { type SubmitEvent, useId, useState } from 'react'

import { AUDIT_ACTIONS, type AuditFilters, fetchAuditEvents } from '../api/audit'
import { isOneOf } from '../api/inspectionTypes'
import { DataTable } from '../components/DataTable'
import { EmptyState } from '../components/EmptyState'
import { ErrorState } from '../components/ErrorState'
import { LoadingState } from '../components/LoadingState'
import { PageHeader } from '../components/PageHeader'
import { secondaryButton, textInput } from '../components/styles'
import { TextField } from '../components/TextField'
import { AUDIT_ACTION_LABELS, describeDetails } from '../features/audit/labels'
import { formatDateTimeWithZone } from '../format'

export function AuditLogPage() {
  const [filters, setFilters] = useState<AuditFilters>({})
  return (
    <>
      <PageHeader
        title="Audit log"
        description="Important actions, newest first. Entries cannot be changed or deleted here."
      />
      <Filters filters={filters} onChange={setFilters} />
      <Events filters={filters} />
    </>
  )
}

interface FiltersProps {
  filters: AuditFilters
  onChange: (filters: AuditFilters) => void
}

function Filters({ filters, onChange }: FiltersProps) {
  const id = useId()
  const [username, setUsername] = useState('')

  function submit(event: SubmitEvent) {
    event.preventDefault()
    onChange({ ...filters, username: username.trim() || undefined })
  }

  return (
    <form
      aria-label="Filter the audit log"
      onSubmit={submit}
      className="mb-4 grid items-end gap-4 rounded border border-line bg-surface p-4 sm:grid-cols-[1fr_1fr_auto]"
    >
      <div>
        <label htmlFor={id} className="mb-1 block text-sm font-medium">
          Action
        </label>
        <select
          id={id}
          value={filters.action ?? ''}
          onChange={({ target }) =>
            onChange({
              ...filters,
              action: isOneOf(AUDIT_ACTIONS, target.value) ? target.value : undefined,
            })
          }
          className={textInput}
        >
          <option value="">All</option>
          {AUDIT_ACTIONS.map((action) => (
            <option key={action} value={action}>
              {AUDIT_ACTION_LABELS[action]}
            </option>
          ))}
        </select>
      </div>
      <TextField
        label="User name"
        value={username}
        onChange={setUsername}
        maxLength={50}
        autoComplete="off"
        spellCheck={false}
      />
      <button type="submit" className={secondaryButton}>
        Search
      </button>
    </form>
  )
}

function Events({ filters }: { filters: AuditFilters }) {
  const query = useInfiniteQuery({
    queryKey: ['audit', filters],
    queryFn: ({ pageParam, signal }) => fetchAuditEvents(filters, pageParam, signal),
    initialPageParam: null as number | null,
    getNextPageParam: (page) => page.next_before,
  })

  if (query.isError) {
    return (
      <ErrorState
        title="The audit log could not be loaded"
        error={query.error}
        isRetrying={query.isFetching}
        onRetry={() => void query.refetch({ cancelRefetch: false })}
      />
    )
  }
  if (!query.data) return <LoadingState label="Loading audit log…" />
  const events = query.data.pages.flatMap(({ items }) => items)
  if (events.length === 0) return <EmptyState title="No entries match these filters" />

  return (
    <>
      <DataTable label="Audit log" columns={['Time', 'User name', 'Action', 'Address', 'Details']}>
        {events.map((event) => (
          <tr key={event.id} className="align-top hover:bg-raised">
            <td className="px-4 py-3 whitespace-nowrap">
              <time dateTime={event.created_at}>{formatDateTimeWithZone(event.created_at)}</time>
            </td>
            <td className="px-4 py-3">
              {event.actor_username ?? <span className="text-muted">Unknown or system</span>}
            </td>
            <td className="px-4 py-3 font-medium whitespace-nowrap">
              {AUDIT_ACTION_LABELS[event.action]}
            </td>
            <td className="px-4 py-3">{event.ip_address}</td>
            <td className="min-w-64 px-4 py-3 text-xs text-muted [overflow-wrap:anywhere]">
              {event.subject_id && <p>subject: {event.subject_id}</p>}
              {describeDetails(event.details).map((line) => (
                <p key={line}>{line}</p>
              ))}
            </td>
          </tr>
        ))}
      </DataTable>
      {query.hasNextPage && (
        <button
          type="button"
          aria-disabled={query.isFetchingNextPage}
          onClick={() => !query.isFetchingNextPage && void query.fetchNextPage()}
          className={`mt-4 ${secondaryButton}`}
        >
          {query.isFetchingNextPage ? 'Loading…' : 'Show older entries'}
        </button>
      )}
    </>
  )
}
