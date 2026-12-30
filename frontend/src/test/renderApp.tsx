import { render } from '@testing-library/react'
import { createMemoryRouter } from 'react-router'

import { App } from '../App'
import { setAccount } from '../features/auth/session'
import { createQueryClient } from '../queryClient'
import { routes } from '../routes'
import { loggedInAccount } from './fakeBackend'

/** Start the complete application at an address, with the real routes and cache. */
export function renderApp(address: string, { staleTime = 0 } = {}) {
  const queryClient = createQueryClient()
  // Repeat failed requests at once instead of after a second.
  queryClient.setDefaultOptions({
    queries: { ...queryClient.getDefaultOptions().queries, retryDelay: 0, staleTime },
  })
  // Most tests start after the login. Without an account, the application asks the backend.
  const account = loggedInAccount()
  if (account) setAccount(queryClient, account)
  const router = createMemoryRouter(routes, { initialEntries: [address] })
  render(<App queryClient={queryClient} router={router} />)
  return router
}
