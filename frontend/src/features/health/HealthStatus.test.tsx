import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { HealthStatus } from './HealthStatus'

// Only the network boundary is replaced. The real API client and UI code run.
const fetchMock = vi.fn<typeof fetch>()

const healthyResponse = () => Response.json({ status: 'ok', service: 'IQIP API', version: '0.1.0' })

function renderHealthStatus() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={queryClient}>
      <HealthStatus />
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  fetchMock.mockReset()
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  vi.useRealTimers()
})

describe('HealthStatus', () => {
  it('shows a checking state while waiting for the backend', () => {
    fetchMock.mockReturnValue(new Promise(() => {}))
    renderHealthStatus()

    expect(screen.getByRole('status')).toHaveTextContent('Checking backend connection')
  })

  it('shows the service details when the backend is healthy', async () => {
    fetchMock.mockResolvedValue(healthyResponse())
    renderHealthStatus()

    expect(await screen.findByText('Backend connected')).toBeInTheDocument()
    expect(screen.getByText('IQIP API, version 0.1.0')).toBeInTheDocument()
    expect(fetchMock.mock.calls[0]?.[0]).toBe('http://api.test/health')
  })

  it.each([
    ['the network fails', () => Promise.reject(new TypeError('Failed to fetch'))],
    ['the server returns an error', () => Promise.resolve(new Response(null, { status: 500 }))],
    ['the response is not a health report', () => Promise.resolve(Response.json({ ok: true }))],
  ])('shows an error when %s', async (_reason, respond) => {
    fetchMock.mockImplementation(respond)
    renderHealthStatus()

    expect(await screen.findByRole('alert')).toHaveTextContent('Backend unavailable')
    expect(screen.queryByText('Backend connected')).not.toBeInTheDocument()
  })

  it('recovers when the user tries again', async () => {
    fetchMock.mockRejectedValueOnce(new TypeError('Failed to fetch'))
    fetchMock.mockResolvedValueOnce(healthyResponse())
    renderHealthStatus()

    fireEvent.click(await screen.findByRole('button', { name: 'Try again' }))

    expect(await screen.findByText('Backend connected')).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('keeps the error and a focused, usable button in place during a retry', async () => {
    fetchMock.mockRejectedValueOnce(new TypeError('Failed to fetch'))
    fetchMock.mockReturnValueOnce(new Promise(() => {}))
    renderHealthStatus()
    const alert = await screen.findByRole('alert')
    const button = screen.getByRole('button', { name: 'Try again' })

    button.focus()
    fireEvent.click(button)

    // The same elements must survive. A replaced button would lose keyboard focus.
    expect(await screen.findByRole('button', { name: 'Checking…' })).toBe(button)
    expect(button).toHaveFocus()
    expect(button).toBeEnabled()
    expect(screen.getByRole('alert')).toBe(alert)

    // Clicking again must not send a second request while one is in progress.
    fireEvent.click(button)
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })

  it('does not repeat the alert on automatic refreshes while the backend is down', async () => {
    vi.useFakeTimers()
    fetchMock.mockRejectedValueOnce(new TypeError('Failed to fetch'))
    fetchMock.mockReturnValueOnce(new Promise(() => {}))
    renderHealthStatus()
    await act(() => vi.advanceTimersByTimeAsync(100))
    const alert = screen.getByRole('alert')

    await act(() => vi.advanceTimersByTimeAsync(30_000))

    expect(fetchMock).toHaveBeenCalledTimes(2)
    expect(screen.getByRole('alert')).toBe(alert)
  })

  it('reports an outage and recovers through automatic refreshes', async () => {
    vi.useFakeTimers()
    fetchMock.mockResolvedValueOnce(healthyResponse())
    fetchMock.mockRejectedValueOnce(new TypeError('Failed to fetch'))
    fetchMock.mockResolvedValueOnce(healthyResponse())
    renderHealthStatus()
    await act(() => vi.advanceTimersByTimeAsync(100))
    expect(screen.getByText('Backend connected')).toBeInTheDocument()

    await act(() => vi.advanceTimersByTimeAsync(30_000))
    expect(screen.getByRole('alert')).toHaveTextContent('Backend unavailable')

    await act(() => vi.advanceTimersByTimeAsync(30_000))
    expect(screen.getByText('Backend connected')).toBeInTheDocument()
  })
})
