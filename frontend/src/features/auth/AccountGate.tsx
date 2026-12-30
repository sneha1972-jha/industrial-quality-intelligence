import type { ReactNode } from 'react'
import { Outlet } from 'react-router'

import type { Permission } from '../../api/accounts'
import { EmptyState } from '../../components/EmptyState'
import { ErrorState } from '../../components/ErrorState'
import { LoadingState } from '../../components/LoadingState'
import { usePageTitle } from '../../hooks/usePageTitle'
import { useQueryError } from '../../hooks/useQueryError'
import { LoginForm } from './LoginForm'
import { PasswordForm } from './PasswordForm'
import { AccountContext, useAccountQuery, useCan } from './session'

/** Shows the application only to a logged-in person. The address stays the same meanwhile. */
export function AccountGate() {
  const query = useAccountQuery()
  const failure = useQueryError(query)
  const account = query.data

  if (failure && account === undefined) {
    return (
      <EntryPage title="IQIP is not available">
        <ErrorState title="The login could not be checked" {...failure} />
      </EntryPage>
    )
  }
  if (account === undefined) {
    return (
      <EntryPage title="IQIP">
        <LoadingState label="Checking login…" />
      </EntryPage>
    )
  }
  if (account === null) {
    return (
      <EntryPage title="Log in">
        <LoginForm />
      </EntryPage>
    )
  }
  if (account.must_change_password) {
    return (
      <EntryPage title="Choose your own password">
        <p className="mb-6 text-sm text-muted">
          You have used a temporary password. Replace it to continue as {account.full_name}.
        </p>
        <PasswordForm />
      </EntryPage>
    )
  }
  return (
    <AccountContext value={account}>
      <Outlet />
    </AccountContext>
  )
}

function EntryPage({ title, children }: { title: string; children: ReactNode }) {
  usePageTitle(title)
  return (
    <main className="flex min-h-screen items-center justify-center bg-canvas px-4 py-10 text-ink">
      <div className="w-full max-w-md rounded border border-t-4 border-line border-t-accent bg-surface p-6 sm:p-8">
        <p className="mb-6 text-sm text-muted">Industrial Quality Intelligence Platform</p>
        <h1 className="mb-6 text-2xl font-semibold">{title}</h1>
        {children}
      </div>
    </main>
  )
}

/** Explains a page that the backend would refuse. */
export function Allowed({ permission, children }: { permission: Permission; children: ReactNode }) {
  return useCan(permission) ? (
    children
  ) : (
    <EmptyState title="Your account cannot open this page">
      Ask an administrator if you need another role.
    </EmptyState>
  )
}
