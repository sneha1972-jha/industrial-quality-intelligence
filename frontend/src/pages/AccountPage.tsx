import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { roleNames } from '../features/auth/labels'
import { PasswordForm } from '../features/auth/PasswordForm'
import { useAccount } from '../features/auth/session'
import { Fact, FactList } from '../features/inspections/FactList'

export function AccountPage() {
  const account = useAccount()
  return (
    <>
      <PageHeader title="My account" />
      <div className="grid items-start gap-6 lg:grid-cols-2">
        <Panel title="Details">
          <FactList>
            <Fact name="Full name">{account.full_name}</Fact>
            <Fact name="User name">{account.username}</Fact>
            <Fact name="Roles">{roleNames(account.roles)}</Fact>
          </FactList>
          <p className="mt-4 text-sm text-muted">
            Your name appears in your reviews. Only an administrator can change names and roles.
          </p>
        </Panel>
        <Panel title="Change password">
          <PasswordForm />
        </Panel>
      </div>
    </>
  )
}
