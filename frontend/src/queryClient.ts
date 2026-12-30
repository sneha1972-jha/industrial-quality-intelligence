import { MutationCache, QueryCache, QueryClient } from '@tanstack/react-query'

import { isLoggedOut } from './api/accounts'
import { ApiError } from './api/client'
import { checkAccountAgain, setAccount } from './features/auth/session'

/** One retry hides a brief problem. A refused request would only be refused again. */
function shouldRetry(failureCount: number, error: Error): boolean {
  const wasRefused = error instanceof ApiError && error.status < 500
  return failureCount < 1 && !wasRefused
}

export function createQueryClient(): QueryClient {
  function onError(error: Error) {
    // The session has ended, for example after a pause. The application then shows the login.
    if (isLoggedOut(error)) setAccount(queryClient, null)
    // An administrator has reset the password.
    if (error instanceof ApiError && error.code === 'password_change_required') {
      void checkAccountAgain(queryClient)
    }
  }

  const queryClient: QueryClient = new QueryClient({
    queryCache: new QueryCache({ onError }),
    mutationCache: new MutationCache({ onError }),
    defaultOptions: {
      // The backend runs on this computer, so requests must work without an internet connection.
      queries: { retry: shouldRetry, networkMode: 'always' },
      mutations: { networkMode: 'always' },
    },
  })
  return queryClient
}
