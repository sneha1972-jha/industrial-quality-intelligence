import { type SubmitEvent, useState } from 'react'

import { errorMessage } from '../../api/errorMessage'
import { FormError } from '../../components/FormError'
import { primaryButton } from '../../components/styles'
import { TextField } from '../../components/TextField'
import { useLogin } from './session'

export function LoginForm() {
  const login = useLogin()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [isIncomplete, setIsIncomplete] = useState(false)

  function submit(event: SubmitEvent) {
    event.preventDefault()
    if (login.isPending) return
    const missing = username.trim() === '' || password === ''
    setIsIncomplete(missing)
    if (missing) return
    login.mutate({ username, password }, { onError: () => setPassword('') })
  }

  const problem = isIncomplete
    ? 'Enter your user name and password.'
    : login.isError && errorMessage(login.error)

  return (
    <form aria-label="Log in" onSubmit={submit} className="space-y-6" noValidate>
      <TextField
        label="User name"
        value={username}
        onChange={setUsername}
        autoComplete="username"
        autoCapitalize="none"
        spellCheck={false}
      />
      <TextField
        label="Password"
        type="password"
        value={password}
        onChange={setPassword}
        autoComplete="current-password"
      />
      {problem && <FormError title="You are not logged in" message={problem} />}
      <button type="submit" aria-disabled={login.isPending} className={`${primaryButton} w-full`}>
        {login.isPending ? 'Logging in…' : 'Log in'}
      </button>
      <p className="text-sm text-muted">
        No account or forgotten password? Ask an administrator of IQIP.
      </p>
    </form>
  )
}
