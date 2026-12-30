import { type SubmitEvent, useState } from 'react'

import { errorMessage } from '../../api/errorMessage'
import type { User } from '../../api/users'
import { FormError } from '../../components/FormError'
import { Panel } from '../../components/Panel'
import { primaryButton, secondaryButton } from '../../components/styles'
import { TextField } from '../../components/TextField'
import { ConfirmButton } from './ConfirmButton'
import { useChangeUser, useResetPassword, useRevokeSessions } from './queries'
import { RoleField } from './RoleField'
import { TemporaryPasswordNote } from './TemporaryPasswordNote'

/** Changes one account. Accounts cannot be deleted, because the history refers to them. */
export function UserEditor({ user, onClose }: { user: User; onClose: () => void }) {
  const change = useChangeUser(user.id)
  const reset = useResetPassword(user.id)
  const revoke = useRevokeSessions(user.id)
  const [fullName, setFullName] = useState(user.full_name)
  const [roles, setRoles] = useState(user.roles)
  const [isActive, setIsActive] = useState(user.is_active)

  const isIncomplete = fullName.trim() === '' || roles.length === 0

  function submit(event: SubmitEvent) {
    event.preventDefault()
    if (change.isPending || isIncomplete) return
    change.mutate({ full_name: fullName.trim(), roles, is_active: isActive })
  }

  const failure = [change, reset, revoke].find((item) => item.isError)

  return (
    <Panel
      title={`Account ${user.username}`}
      action={
        <button type="button" onClick={onClose} className={secondaryButton}>
          Close
        </button>
      }
    >
      <form aria-label="Change account" onSubmit={submit} className="space-y-6" noValidate>
        <TextField label="Full name" value={fullName} onChange={setFullName} maxLength={100} />
        <RoleField roles={roles} onChange={setRoles} />
        <label className="flex w-fit cursor-pointer items-center gap-3 text-sm">
          <input
            type="checkbox"
            checked={isActive}
            onChange={({ target }) => setIsActive(target.checked)}
            className="size-4 accent-accent"
          />
          The person can log in
        </label>
        <p className="text-sm text-muted">
          New roles or a blocked login end all sessions of the person at once.
        </p>
        {isIncomplete ? (
          <FormError
            title="The account cannot be saved like this"
            message="Enter a full name and choose at least one role."
          />
        ) : (
          failure && (
            <FormError title="The change was not made" message={errorMessage(failure.error)} />
          )
        )}
        <button type="submit" aria-disabled={change.isPending} className={primaryButton}>
          {change.isPending ? 'Saving…' : 'Save changes'}
        </button>
      </form>
      <div className="mt-6 flex flex-wrap items-start gap-3 border-t border-line pt-6">
        {reset.data ? (
          <TemporaryPasswordNote result={reset.data} onDone={reset.reset} />
        ) : (
          <ConfirmButton
            label="Reset password"
            question={`${user.username} is logged out everywhere and needs the new temporary password.`}
            isPending={reset.isPending}
            onConfirm={() => reset.mutate()}
          />
        )}
        <ConfirmButton
          label="End all sessions"
          question={`${user.username} must log in again on every device. The password stays the same.`}
          isPending={revoke.isPending}
          onConfirm={() => revoke.mutate()}
        />
      </div>
    </Panel>
  )
}
