import type { AuditAction } from '../../api/audit'

export const AUDIT_ACTION_LABELS: Record<AuditAction, string> = {
  login: 'Logged in',
  login_failed: 'Login failed',
  logout: 'Logged out',
  password_changed: 'Password changed',
  inspection_created: 'Inspection created',
  image_uploaded: 'Image uploaded',
  analysis_started: 'AI analysis started',
  analysis_finished: 'AI analysis finished',
  review_submitted: 'Review submitted',
  review_history_viewed: 'Review history viewed',
  report_generated: 'Report created',
  report_exported: 'Report export started',
  user_created: 'Account created',
  user_changed: 'Account changed',
  password_reset: 'Password reset',
  sessions_revoked: 'Sessions ended',
}

const isChange = (value: unknown): value is { from: unknown; to: unknown } =>
  typeof value === 'object' && value !== null && 'from' in value && 'to' in value

const show = (value: unknown): string =>
  Array.isArray(value) ? value.join(', ') || 'none' : String(value)

/** Turn the details of an event into readable lines, such as "roles: inspector → administrator". */
export const describeDetails = (details: Record<string, unknown>): string[] =>
  Object.entries(details)
    .filter(([, value]) => value !== null)
    .map(([name, value]) => {
      const label = name.replaceAll('_', ' ')
      return isChange(value)
        ? `${label}: ${show(value.from)} → ${show(value.to)}`
        : `${label}: ${show(value)}`
    })
