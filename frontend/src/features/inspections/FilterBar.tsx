import { type ReactNode, type SubmitEvent, useId, useState } from 'react'

import type { InspectionFilters } from '../../api/inspections'
import {
  IMAGING_METHODS,
  isOneOf,
  REVIEW_STATUSES,
  STAGES,
  STATUSES,
  TARGETS,
} from '../../api/inspectionTypes'
import { secondaryButton, textInput } from '../../components/styles'
import { checkBatchReference } from './batchReference'
import {
  IMAGING_METHOD_LABELS,
  REVIEW_STATUS_LABELS,
  STAGE_LABELS,
  STATUS_LABELS,
  TARGET_LABELS,
} from './labels'

interface FilterBarProps {
  filters: InspectionFilters
  onChange: (filters: InspectionFilters) => void
}

export function FilterBar({ filters, onChange }: FilterBarProps) {
  const isFiltered = Object.values(filters).some(Boolean)

  return (
    <div className="mb-4 grid gap-4 rounded border border-line bg-surface p-4 sm:grid-cols-2 lg:grid-cols-5">
      <SelectFilter
        label="Target"
        options={TARGETS}
        labels={TARGET_LABELS}
        value={filters.target}
        onChange={(target) => onChange({ ...filters, target })}
      />
      <SelectFilter
        label="Imaging method"
        options={IMAGING_METHODS}
        labels={IMAGING_METHOD_LABELS}
        value={filters.imaging_method}
        onChange={(imaging_method) => onChange({ ...filters, imaging_method })}
      />
      <SelectFilter
        label="Stage"
        options={STAGES}
        labels={STAGE_LABELS}
        value={filters.stage}
        onChange={(stage) => onChange({ ...filters, stage })}
      />
      <SelectFilter
        label="Status"
        options={STATUSES}
        labels={STATUS_LABELS}
        value={filters.status}
        onChange={(status) => onChange({ ...filters, status })}
      />
      <SelectFilter
        label="Human review"
        options={REVIEW_STATUSES}
        labels={REVIEW_STATUS_LABELS}
        value={filters.review_status}
        onChange={(review_status) => onChange({ ...filters, review_status })}
      />
      <BatchSearch
        // Start again with the applied value when it changes elsewhere, such as "Clear filters".
        key={filters.batch_reference ?? ''}
        applied={filters.batch_reference ?? ''}
        onSearch={(value) => onChange({ ...filters, batch_reference: value || undefined })}
      >
        {isFiltered && (
          <button type="button" onClick={() => onChange({})} className={secondaryButton}>
            Clear filters
          </button>
        )}
      </BatchSearch>
    </div>
  )
}

interface SelectFilterProps<T extends string> {
  label: string
  options: readonly T[]
  labels: Record<T, string>
  value: T | undefined
  onChange: (value: T | undefined) => void
}

function SelectFilter<T extends string>({
  label,
  options,
  labels,
  value,
  onChange,
}: SelectFilterProps<T>) {
  const id = useId()
  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-sm font-medium">
        {label}
      </label>
      <select
        id={id}
        value={value ?? ''}
        onChange={({ target }) =>
          onChange(isOneOf(options, target.value) ? target.value : undefined)
        }
        className={textInput}
      >
        <option value="">All</option>
        {options.map((option) => (
          <option key={option} value={option}>
            {labels[option]}
          </option>
        ))}
      </select>
    </div>
  )
}

interface BatchSearchProps {
  applied: string
  onSearch: (value: string) => void
  children: ReactNode
}

function BatchSearch({ applied, onSearch, children }: BatchSearchProps) {
  const id = useId()
  const [value, setValue] = useState(applied)
  const [error, setError] = useState<string | null>(null)

  function search(event: SubmitEvent) {
    event.preventDefault()
    const problem = checkBatchReference(value)
    setError(problem)
    if (problem === null) onSearch(value.trim())
  }

  return (
    <form role="search" onSubmit={search} className="sm:col-span-2 lg:col-span-5">
      <label htmlFor={id} className="mb-1 block text-sm font-medium">
        Batch reference
      </label>
      <div className="flex flex-wrap gap-2">
        <input
          id={id}
          type="search"
          value={value}
          onChange={({ target }) => setValue(target.value)}
          aria-invalid={error !== null}
          aria-describedby={`${id}-hint`}
          className={`${textInput} max-w-md flex-1 basis-56`}
        />
        <button type="submit" className={secondaryButton}>
          Search
        </button>
        {children}
      </div>
      <p
        id={`${id}-hint`}
        className={`mt-1 text-sm ${error === null ? 'text-muted' : 'text-critical'}`}
      >
        {error ?? 'Enter the complete reference. Capital letters matter.'}
      </p>
    </form>
  )
}
