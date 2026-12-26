const LOCAL_API_BASE_URL = 'http://localhost:8000'

/**
 * Decide which backend address to use. Throws if the configuration is unusable.
 *
 * Both the app and vite.config.ts call this, so a bad value stops the build
 * instead of reaching users.
 */
export function resolveApiBaseUrl(value: string | undefined, isProduction: boolean): string {
  const configured = value?.trim()

  if (!configured) {
    if (isProduction) {
      throw new Error(
        'VITE_API_BASE_URL is missing. Production builds need the backend address, ' +
          'for example VITE_API_BASE_URL=https://api.example.com',
      )
    }
    return LOCAL_API_BASE_URL
  }

  // The pattern catches "localhost:8000" and "http:example.com", which URL accepts.
  if (!/^https?:\/\//i.test(configured) || !URL.canParse(configured)) {
    throw new Error(
      'VITE_API_BASE_URL is not a valid URL. Use a full address that starts with ' +
        'http:// or https://, for example https://api.example.com',
    )
  }

  const url = new URL(configured)
  if (url.username || url.password || url.search || url.hash) {
    throw new Error('VITE_API_BASE_URL must not contain a username, password, "?" or "#"')
  }

  // Remove trailing slashes so that `${apiBaseUrl}/health` is always correct.
  return (url.origin + url.pathname).replace(/\/+$/, '')
}
