/** The audit log. The actions mirror backend/app/core/audit_actions.py. */
import { getJson, isRecord } from './client'
import { isDate, isOneOf } from './inspectionTypes'

export const AUDIT_ACTIONS = [
  'login',
  'login_failed',
  'logout',
  'password_changed',
  'inspection_created',
  'image_uploaded',
  'analysis_started',
  'analysis_finished',
  'review_submitted',
  'review_history_viewed',
  'report_generated',
  'report_exported',
  'user_created',
  'user_changed',
  'password_reset',
  'sessions_revoked',
] as const
export type AuditAction = (typeof AUDIT_ACTIONS)[number]

export interface AuditEvent {
  id: number
  created_at: string
  action: AuditAction
  /** Null for the system, the command line and logins with an unknown name */
  actor_username: string | null
  subject_id: string | null
  ip_address: string | null
  details: Record<string, unknown>
}

export interface AuditPage {
  /** Newest first */
  items: AuditEvent[]
  next_before: number | null
}

export interface AuditFilters {
  action?: AuditAction
  username?: string
}

const isText = (value: unknown) => value === null || typeof value === 'string'

function isAuditEvent(value: unknown): value is AuditEvent {
  return (
    isRecord(value) &&
    typeof value.id === 'number' &&
    isDate(value.created_at) &&
    isOneOf(AUDIT_ACTIONS, value.action) &&
    isText(value.actor_username) &&
    isText(value.subject_id) &&
    isText(value.ip_address) &&
    isRecord(value.details)
  )
}

const isAuditPage = (value: unknown): value is AuditPage =>
  isRecord(value) &&
  Array.isArray(value.items) &&
  value.items.every(isAuditEvent) &&
  (value.next_before === null || typeof value.next_before === 'number')

export function fetchAuditEvents(
  { action, username }: AuditFilters,
  before: number | null,
  signal: AbortSignal,
): Promise<AuditPage> {
  const params = new URLSearchParams()
  if (action) params.set('action', action)
  if (username) params.set('username', username)
  if (before !== null) params.set('before', String(before))
  return getJson(`/api/v1/audit-events?${params}`, isAuditPage, { signal })
}
