import { afterEach, expect, it, vi } from 'vitest'

import { fetchHealth } from './health'

afterEach(() => {
  vi.restoreAllMocks()
})

it('stops waiting when the backend does not answer in time', async () => {
  // Control the timeout directly, so that the test does not really wait 5 seconds.
  const timeout = new AbortController()
  const timeoutSpy = vi.spyOn(AbortSignal, 'timeout').mockReturnValue(timeout.signal)
  // Like the real fetch, this never answers and only fails when it is aborted.
  const hangingFetch: typeof fetch = (_url, options) =>
    new Promise((_resolve, reject) => {
      const signal = options?.signal
      signal?.addEventListener('abort', () => reject(signal.reason))
    })
  vi.stubGlobal('fetch', hangingFetch)

  const request = fetchHealth(new AbortController().signal)
  timeout.abort(new DOMException('Too slow', 'TimeoutError'))

  await expect(request).rejects.toMatchObject({ name: 'TimeoutError' })
  expect(timeoutSpy).toHaveBeenCalledWith(5000)
})
