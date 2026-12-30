import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import type { Plugin } from 'vite'
import { defineConfig } from 'vitest/config'

import { resolveApiBaseUrl } from './src/resolveApiBaseUrl.ts'

/** Stops the build or development server early if the backend address is unusable. */
const checkApiBaseUrl: Plugin = {
  name: 'check-api-base-url',
  configResolved({ command, env, mode }) {
    // Unit tests set their own address and must not depend on a personal .env file.
    const isUnitTest = command === 'serve' && mode === 'test'
    if (!isUnitTest) {
      resolveApiBaseUrl(env.VITE_API_BASE_URL, command === 'build')
    }
  },
}

/** The backend sets its own headers. A production web server must set these for the frontend. */
const securityHeaders = {
  'Content-Security-Policy': "frame-ancestors 'none'",
  'X-Frame-Options': 'DENY',
  'X-Content-Type-Options': 'nosniff',
  'Referrer-Policy': 'no-referrer',
}

export default defineConfig({
  plugins: [checkApiBaseUrl, react(), tailwindcss()],
  // Frontend and backend share one .env file in the repository root.
  // Vite only exposes variables that start with VITE_ to the browser.
  envDir: '..',
  server: {
    port: 5173,
    // Fail instead of silently moving to a port the backend does not allow.
    strictPort: true,
    headers: securityHeaders,
  },
  preview: { headers: securityHeaders },
  test: {
    environment: 'jsdom',
    setupFiles: './src/test/setup.ts',
    // Keep a developer's personal .env from affecting the tests.
    env: { VITE_API_BASE_URL: 'http://api.test' },
    unstubGlobals: true,
    testTimeout: 30_000,
    // Limit memory use on small development machines.
    maxWorkers: 2,
  },
})
