import { Link } from 'react-router'

import { PageHeader } from '../components/PageHeader'
import { textLink } from '../components/styles'

export function NotFoundPage() {
  return (
    <>
      <PageHeader title="Page not found" description="This address does not exist." />
      <Link to="/" className={textLink}>
        Go to the dashboard
      </Link>
    </>
  )
}
