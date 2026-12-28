import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { createBrowserRouter } from 'react-router'

import { App } from './App'
import './index.css'
import { createQueryClient } from './queryClient'
import { routes } from './routes'

const rootElement = document.getElementById('root')
if (!rootElement) {
  throw new Error('Root element not found in index.html')
}

createRoot(rootElement).render(
  <StrictMode>
    <App queryClient={createQueryClient()} router={createBrowserRouter(routes)} />
  </StrictMode>,
)
