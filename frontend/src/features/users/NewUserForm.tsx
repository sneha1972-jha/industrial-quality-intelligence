import { type SubmitEvent, useState } from 'react'

import type { Role } from '../../api/accounts'
import { ApiError } from '../../api/client'
import { errorMessage } from '../../api/errorMessage'
import { FormError } from '../../components/FormError'
import { primaryButton } from '../../components/styles'
import { TextField } from '../../components/TextField'
import { useCreateUser } from './queries'
import { RoleField } from './RoleField'
import { TemporaryPasswordNote } from './TemporaryPasswordNote'

const USERNAME_HINT = '3 to 50 lowercase letters, digits, dots, hyphens or underscores'

function describe(error: unknown): string {
  const isBadName =
    error instanceof ApiError && error.fieldErrors.some(({ field }) => field === 'username')
  return isBadName ? `The user name needs ${USERNAME_HINT}.` : errorMessage(error)
}

export function NewUserForm() {
  const create = useCreateUser()
  const [username, setUsername] = useState('')
  const [fullName, setFullName] = useState('')
  const [roles, setRoles] = useState<Role[]>([])
  const [isIncomplete, setIsIncomplete] = useState(false)

  function submit(event: SubmitEvent) {
    event.preventDefault()
    if (create.isPending) return
    const missing = username.trim() === '' || fullName.trim() === '' || roles.length === 0
    setIsIncomplete(missing)
    if (missing) return
    create.mutate(
      { username: username.trim(), full_name: fullName.trim(), roles },
      {
        onSuccess: () => {
          setUsername('')
          setFullName('')
          setRoles([])
        },
      },
    )
  }

  if (create.data) return <TemporaryPasswordNote result={create.data} onDone={create.reset} />

  const problem = isIncomplete
    ? 'Enter both names and choose at least one role.'
    : create.isError && describe(create.error)

  return (
    <form aria-label="New account" onSubmit={submit} className="space-y-6" noValidate>
      <TextField
        label="User name"
        value={username}
        onChange={setUsername}
        maxLength={50}
        autoComplete="off"
        autoCapitalize="none"
        spellCheck={false}
        hint={`${USERNAME_HINT}. It cannot be changed later.`}
      />
      <TextField
        label="Full name"
        value={fullName}
        onChange={setFullName}
        maxLength={100}
        autoComplete="off"
        hint="Appears in reviews and reports"
      />
      <RoleField roles={roles} onChange={setRoles} />
      {problem && <FormError title="The account was not created" message={problem} />}
      <button type="submit" aria-disabled={create.isPending} className={primaryButton}>
        {create.isPending ? 'Creating…' : 'Create account'}
      </button>
    </form>
  )
}
