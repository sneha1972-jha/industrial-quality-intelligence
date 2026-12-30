/** Login and the own account. The types mirror backend/app/schemas/accounts.py. */
import { ApiError, getJson, isRecord, sendJson, sendWithoutAnswer } from './client'
import { isOneOf } from './inspectionTypes'

export const ROLES = ['inspector', 'quality_reviewer', 'quality_manager', 'administrator'] as const
export type Role = (typeof ROLES)[number]

export type Permission =
  | 'inspection:read'
  | 'inspection:create'
  | 'analysis:start'
  | 'review:read'
  | 'review:create'
  | 'report:create'
  | 'user:manage'
  | 'audit:read'

export interface Account {
  username: string
  full_name: string
  roles: Role[]
  /** Used only to hide what the backend would refuse. The backend checks every request. */
  permissions: string[]
  must_change_password: boolean
}

export const isRoleList = (value: unknown): value is Role[] =>
  Array.isArray(value) && value.every((item) => isOneOf(ROLES, item))

function isAccount(value: unknown): value is Account {
  return (
    isRecord(value) &&
    typeof value.username === 'string' &&
    typeof value.full_name === 'string' &&
    isRoleList(value.roles) &&
    Array.isArray(value.permissions) &&
    value.permissions.every((item) => typeof item === 'string') &&
    typeof value.must_change_password === 'boolean'
  )
}

/** Nobody is logged in, or the session has ended. */
export const isLoggedOut = (error: unknown) =>
  error instanceof ApiError && error.code === 'not_authenticated'

/** Return the logged-in person, or null if nobody is logged in. */
export async function fetchAccount(signal: AbortSignal): Promise<Account | null> {
  try {
    return await getJson('/api/v1/auth/me', isAccount, { signal })
  } catch (error) {
    if (isLoggedOut(error)) return null
    throw error
  }
}

export function logIn(username: string, password: string): Promise<Account> {
  return sendJson('POST', '/api/v1/auth/login', { username, password }, isAccount)
}

export async function logOut(): Promise<void> {
  try {
    await sendWithoutAnswer('POST', '/api/v1/auth/logout')
  } catch (error) {
    // The session had already ended, which is what the person wants.
    if (!isLoggedOut(error)) throw error
  }
}

export function changePassword(current: string, replacement: string): Promise<Account> {
  const body = { current_password: current, new_password: replacement }
  return sendJson('POST', '/api/v1/auth/password', body, isAccount)
}
