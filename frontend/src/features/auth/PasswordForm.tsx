import { type SubmitEvent, useState } from 'react'

import { errorMessage } from '../../api/errorMessage'
import { FormError } from '../../components/FormError'
import { primaryButton } from '../../components/styles'
import { TextField } from '../../components/TextField'
import { useChangePassword } from './session'

/** Replaces the own password. The backend decides whether the new one is good enough. */
export function PasswordForm() {
  const change = useChangePassword()
  const [current, setCurrent] = useState('')
  const [replacement, setReplacement] = useState('')
  const [repeated, setRepeated] = useState('')
  const [mistake, setMistake] = useState<string | null>(null)

  function submit(event: SubmitEvent) {
    event.preventDefault()
    if (change.isPending) return
    const found =
      current === '' || replacement === ''
        ? 'Enter your current and your new password.'
        : replacement !== repeated
          ? 'The new passwords are different.'
          : null
    setMistake(found)
    if (found) return
    change.mutate(
      { current, replacement },
      {
        onSuccess: () => {
          setCurrent('')
          setReplacement('')
          setRepeated('')
        },
      },
    )
  }

  const problem = mistake ?? (change.isError ? errorMessage(change.error) : null)

  return (
    <form aria-label="Change password" onSubmit={submit} className="space-y-6" noValidate>
      <TextField
        label="Current password"
        type="password"
        value={current}
        onChange={setCurrent}
        autoComplete="current-password"
      />
      <TextField
        label="New password"
        type="password"
        value={replacement}
        onChange={setReplacement}
        autoComplete="new-password"
        hint="At least 12 characters, without your user name. Several words are easy to remember."
      />
      <TextField
        label="Repeat new password"
        type="password"
        value={repeated}
        onChange={setRepeated}
        autoComplete="new-password"
      />
      {problem && <FormError title="The password was not changed" message={problem} />}
      <button type="submit" aria-disabled={change.isPending} className={primaryButton}>
        {change.isPending ? 'Saving…' : 'Change password'}
      </button>
    </form>
  )
}
