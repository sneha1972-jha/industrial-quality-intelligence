import { useState } from 'react'

import type { User } from '../api/users'
import { DataTable } from '../components/DataTable'
import { ErrorState } from '../components/ErrorState'
import { LoadingState } from '../components/LoadingState'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'

import { textLink } from '../components/styles'
import { roleNames } from '../features/auth/labels'
import { Pagination } from '../features/inspections/Pagination'
import { NewUserForm } from '../features/users/NewUserForm'
import { USERS_PER_PAGE, useUsers } from '../features/users/queries'
import { UserEditor } from '../features/users/UserEditor'
import { formatDateTime } from '../format'
import { useQueryError } from '../hooks/useQueryError'

function LoginState({ user }: { user: User }) {
  if (!user.is_active) return <span className="text-critical">Blocked</span>
  if (user.temporary_password_expires_at) {
    return (
      <span className="text-muted">
        Temporary password until {formatDateTime(user.temporary_password_expires_at)}
      </span>
    )
  }
  return <span className="text-healthy">Active</span>
}

export function UsersPage() {
  const [page, setPage] = useState(1)
  const [openId, setOpenId] = useState<string | null>(null)
  const query = useUsers(page)
  const failure = useQueryError(query)
  const open = query.data?.items.find(({ id }) => id === openId)

  return (
    <>
      <PageHeader title="Users" description="Who can use IQIP, and for what" />
      <div className="grid items-start gap-6 lg:grid-cols-[3fr_2fr]">
        <div className="min-w-0">
          {failure ? (
            <ErrorState title="The accounts could not be loaded" {...failure} />
          ) : !query.data ? (
            <LoadingState label="Loading accounts…" />
          ) : (
            <>
              <DataTable label="Accounts" columns={['User name', 'Full name', 'Roles', 'Login']}>
                {query.data.items.map((user) => (
                  <tr key={user.id} className="hover:bg-raised">
                    <th scope="row" className="px-4 py-3 font-normal">
                      <button
                        type="button"
                        aria-pressed={user.id === openId}
                        onClick={() => setOpenId(user.id)}
                        className={`whitespace-nowrap ${textLink}`}
                      >
                        {user.username}
                      </button>
                    </th>
                    <td className="px-4 py-3 [overflow-wrap:anywhere]">{user.full_name}</td>
                    <td className="px-4 py-3">{roleNames(user.roles)}</td>
                    <td className="px-4 py-3">
                      <LoginState user={user} />
                    </td>
                  </tr>
                ))}
              </DataTable>
              <Pagination
                page={page}
                pageSize={USERS_PER_PAGE}
                total={query.data.total}
                onChange={setPage}
              />
            </>
          )}
        </div>
        {open ? (
          <UserEditor key={open.id} user={open} onClose={() => setOpenId(null)} />
        ) : (
          <Panel title="New account">
            <NewUserForm />
          </Panel>
        )}
      </div>
    </>
  )
}
