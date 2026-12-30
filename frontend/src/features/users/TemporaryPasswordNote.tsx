import type { TemporaryPassword } from '../../api/users'
import { secondaryButton } from '../../components/styles'
import { formatDateTime } from '../../format'

interface TemporaryPasswordNoteProps {
  result: TemporaryPassword
  onDone: () => void
}

/** The only moment when the temporary password is visible. */
export function TemporaryPasswordNote({ result, onDone }: TemporaryPasswordNoteProps) {
  const { user, temporary_password } = result
  return (
    <div role="status" className="rounded border border-accent/60 bg-accent/10 p-4 text-sm">
      <p className="font-medium">Temporary password for {user.username}</p>
      <p className="my-3 rounded bg-canvas px-3 py-2 font-mono text-lg select-all [overflow-wrap:anywhere]">
        {temporary_password}
      </p>
      <p className="mb-4 text-muted">
        It is shown only now. Give it to the person in a safe way. It must be replaced at the first
        login
        {user.temporary_password_expires_at &&
          ` and expires on ${formatDateTime(user.temporary_password_expires_at)}`}
        .
      </p>
      <button type="button" onClick={onDone} className={secondaryButton}>
        Hide password
      </button>
    </div>
  )
}
