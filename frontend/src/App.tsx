import { type QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type { ComponentProps } from 'react'
import { RouterProvider } from 'react-router'

import { NotificationProvider } from './components/notifications'

interface AppProps {
  queryClient: QueryClient
  router: ComponentProps<typeof RouterProvider>['router']
}

/** Provides what every page needs. The pages themselves are listed in routes.tsx. */
export function App({ queryClient, router }: AppProps) {
  return (
    <QueryClientProvider client={queryClient}>
      <NotificationProvider>
        <RouterProvider router={router} />
      </NotificationProvider>
    </QueryClientProvider>
  )
}
