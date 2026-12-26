// @vitest-environment node
import { resolveConfig } from 'vite'
import { afterEach, describe, expect, it, vi } from 'vitest'

// Loads the real vite.config.ts, as `npm run build` and `npm run dev` do.
// `envDir: false` ignores the developer's own .env file.
const startBuild = () => resolveConfig({ envDir: false, mode: 'production' }, 'build')
const startDevServer = () => resolveConfig({ envDir: false, mode: 'development' }, 'serve')

afterEach(() => {
  vi.unstubAllEnvs()
})

describe('vite.config.ts', () => {
  it('stops a build when the backend address is missing', async () => {
    vi.stubEnv('VITE_API_BASE_URL', undefined)

    await expect(startBuild()).rejects.toThrow('VITE_API_BASE_URL is missing')
  })

  it('stops a build when the backend address is invalid', async () => {
    vi.stubEnv('VITE_API_BASE_URL', 'api.example.com')

    await expect(startBuild()).rejects.toThrow('not a valid URL')
  })

  it('allows a build with a valid backend address', async () => {
    vi.stubEnv('VITE_API_BASE_URL', 'https://api.example.com')

    await expect(startBuild()).resolves.toBeDefined()
  })

  it('starts the development server without any configuration', async () => {
    vi.stubEnv('VITE_API_BASE_URL', undefined)

    await expect(startDevServer()).resolves.toBeDefined()
  })

  it('stops the development server when the backend address is invalid', async () => {
    vi.stubEnv('VITE_API_BASE_URL', 'localhost:8000')

    await expect(startDevServer()).rejects.toThrow('not a valid URL')
  })
})
