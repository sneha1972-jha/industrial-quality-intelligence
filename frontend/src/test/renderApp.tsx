import { render } from '@testing-library/react'
import { createMemoryRouter } from 'react-router'

import { App } from '../App'
import { createQueryClient } from '../queryClient'
import { routes } from '../routes'

/** Start the complete application at an address, with the real routes and cache. */
export function renderApp(address: string, { staleTime = 0 } = {}) {
  const queryClient = createQueryClient()
  // Repeat failed requests at once instead of after a second.
  queryClient.setDefaultOptions({
    queries: { ...queryClient.getDefaultOptions().queries, retryDelay: 0, staleTime },
  })
  const router = createMemoryRouter(routes, { initialEntries: [address] })
  render(<App queryClient={queryClient} router={router} />)
  return router
}
