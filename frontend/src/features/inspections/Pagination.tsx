import { secondaryButton } from '../../components/styles'
import { formatCount } from '../../format'

interface PaginationProps {
  page: number
  pageSize: number
  total: number
  onChange: (page: number) => void
}

export function Pagination({ page, pageSize, total, onChange }: PaginationProps) {
  const pageCount = Math.max(1, Math.ceil(total / pageSize))
  const first = (page - 1) * pageSize + 1
  const last = Math.min(page * pageSize, total)

  return (
    <nav
      aria-label="Pages"
      className="mt-4 flex flex-wrap items-center justify-between gap-4 text-sm"
    >
      <p className="text-slate-600">
        Showing {formatCount(first)}–{formatCount(last)} of {formatCount(total)}
      </p>
      <div className="flex items-center gap-3">
        <PageButton label="Previous" target={page - 1} pageCount={pageCount} onChange={onChange} />
        <span>
          Page {formatCount(page)} of {formatCount(pageCount)}
        </span>
        <PageButton label="Next" target={page + 1} pageCount={pageCount} onChange={onChange} />
      </div>
    </nav>
  )
}

interface PageButtonProps {
  label: string
  target: number
  pageCount: number
  onChange: (page: number) => void
}

function PageButton({ label, target, pageCount, onChange }: PageButtonProps) {
  const isAvailable = target >= 1 && target <= pageCount
  return (
    // Not disabled, because reaching the last page would lose keyboard focus.
    <button
      type="button"
      aria-disabled={!isAvailable}
      onClick={() => isAvailable && onChange(target)}
      className={secondaryButton}
    >
      {label}
    </button>
  )
}
