import type { Role } from '../../api/accounts'

export const ROLE_LABELS: Record<Role, string> = {
  inspector: 'Inspector',
  quality_reviewer: 'Quality reviewer',
  quality_manager: 'Quality manager',
  administrator: 'Administrator',
}

export const ROLE_DESCRIPTIONS: Record<Role, string> = {
  inspector: 'Creates inspections and starts analyses',
  quality_reviewer: 'Decides about findings and parts, and creates reports',
  quality_manager: 'Reads inspections, reviews and reports',
  administrator: 'Manages accounts and reads the audit log, but sees no inspections',
}

export const roleNames = (roles: readonly Role[]) =>
  roles.map((role) => ROLE_LABELS[role]).join(', ') || 'No role'
