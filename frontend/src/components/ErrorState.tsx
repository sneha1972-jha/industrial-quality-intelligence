import { errorMessage } from '../api/errorMessage'
import { secondaryButton } from './styles'

interface ErrorStateProps {
  title: string
  error: unknown
  isRetrying: boolean
  onRetry: () => void
}

/** Explains a failed request and offers to repeat it. */
export function ErrorState({ title, error, isRetrying, onRetry }: ErrorStateProps) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-4 rounded border border-critical/50 bg-critical/10 p-4">
      <div role="alert">
        <p className="font-medium text-critical">{title}</p>
        <p className="mt-1 text-sm text-muted">{errorMessage(error)}</p>
      </div>
      {/* Not disabled while retrying, because that would lose keyboard focus. */}
      <button type="button" onClick={onRetry} className={secondaryButton}>
        {isRetrying ? 'Trying again…' : 'Try again'}
      </button>
    </div>
  )
}
