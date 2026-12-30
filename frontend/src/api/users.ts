/** Account management for administrators. */
import { isRoleList, type Role } from './accounts'
import { getJson, isRecord, sendJson } from './client'
import { isDate } from './inspectionTypes'

export interface User {
  id: string
  username: string
  full_name: string
  roles: Role[]
  is_active: boolean
  /** Set while the person has not replaced the temporary password. */
  temporary_password_expires_at: string | null
  created_at: string
}

export interface UserPage {
  items: User[]
  total: number
}

export interface NewUser {
  username: string
  full_name: string
  roles: Role[]
}

export type UserChanges = Partial<Pick<User, 'full_name' | 'roles' | 'is_active'>>

/** The backend shows a temporary password only once. */
export interface TemporaryPassword {
  user: User
  temporary_password: string
}

function isUser(value: unknown): value is User {
  return (
    isRecord(value) &&
    typeof value.id === 'string' &&
    typeof value.username === 'string' &&
    typeof value.full_name === 'string' &&
    isRoleList(value.roles) &&
    typeof value.is_active === 'boolean' &&
    (value.temporary_password_expires_at === null || isDate(value.temporary_password_expires_at)) &&
    isDate(value.created_at)
  )
}

const isUserPage = (value: unknown): value is UserPage =>
  isRecord(value) &&
  Array.isArray(value.items) &&
  value.items.every(isUser) &&
  typeof value.total === 'number'

const isTemporaryPassword = (value: unknown): value is TemporaryPassword =>
  isRecord(value) && isUser(value.user) && typeof value.temporary_password === 'string'

const isRevocation = (value: unknown): value is { revoked: number } =>
  isRecord(value) && typeof value.revoked === 'number'

const path = '/api/v1/users'

export const fetchUsers = (limit: number, offset: number, signal: AbortSignal) =>
  getJson(`${path}?limit=${limit}&offset=${offset}`, isUserPage, { signal })

export const createUser = (user: NewUser) => sendJson('POST', path, user, isTemporaryPassword)

export const changeUser = (id: string, changes: UserChanges) =>
  sendJson('PATCH', `${path}/${encodeURIComponent(id)}`, changes, isUser)

export const resetPassword = (id: string) =>
  sendJson('POST', `${path}/${encodeURIComponent(id)}/password-reset`, null, isTemporaryPassword)

export const revokeSessions = (id: string) =>
  sendJson('POST', `${path}/${encodeURIComponent(id)}/session-revocation`, null, isRevocation)
