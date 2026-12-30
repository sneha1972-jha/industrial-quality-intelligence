import { type Role, ROLES } from '../../api/accounts'
import { ROLE_DESCRIPTIONS, ROLE_LABELS } from '../auth/labels'

interface RoleFieldProps {
  roles: readonly Role[]
  onChange: (roles: Role[]) => void
}

/** One person can have several roles. */
export function RoleField({ roles, onChange }: RoleFieldProps) {
  return (
    <fieldset>
      <legend className="mb-2 text-sm font-medium">Roles</legend>
      <div className="grid gap-2 sm:grid-cols-2">
        {ROLES.map((role) => (
          <label
            key={role}
            className="flex cursor-pointer items-start gap-3 rounded border border-line-strong px-3 py-2 text-sm hover:bg-raised has-checked:border-accent has-checked:bg-accent/10 has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-accent"
          >
            <input
              type="checkbox"
              checked={roles.includes(role)}
              onChange={({ target }) =>
                onChange(
                  ROLES.filter((item) => (item === role ? target.checked : roles.includes(item))),
                )
              }
              className="mt-0.5 size-4 accent-accent outline-none"
            />
            <span className="font-medium">
              {ROLE_LABELS[role]}
              <span className="block font-normal text-muted">{ROLE_DESCRIPTIONS[role]}</span>
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  )
}
