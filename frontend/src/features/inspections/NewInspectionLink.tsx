import { Link } from 'react-router'

import { primaryButton, textLink } from '../../components/styles'
import { useCan } from '../auth/session'

/** The way to a new inspection, for people who may create one. */
export function NewInspectionLink({ isFirst = false }: { isFirst?: boolean }) {
  if (!useCan('inspection:create')) return null
  return (
    <Link to="/inspections/new" className={isFirst ? textLink : primaryButton}>
      {isFirst ? 'Create the first inspection' : 'New inspection'}
    </Link>
  )
}
