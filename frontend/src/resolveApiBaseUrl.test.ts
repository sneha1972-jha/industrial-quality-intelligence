import { describe, expect, it } from 'vitest'

import { resolveApiBaseUrl } from './resolveApiBaseUrl'

describe('resolveApiBaseUrl', () => {
  it.each([undefined, '', '   '])('uses the local backend in development for %j', (value) => {
    expect(resolveApiBaseUrl(value, false)).toBe('http://localhost:8000')
  })

  it.each([undefined, '', '   '])('requires a value in production, rejecting %j', (value) => {
    expect(() => resolveApiBaseUrl(value, true)).toThrow('VITE_API_BASE_URL is missing')
  })

  it.each([
    ['https://api.example.com', 'https://api.example.com'],
    ['https://api.example.com/', 'https://api.example.com'],
    ['https://example.com/iqip/api//', 'https://example.com/iqip/api'],
    [' http://127.0.0.1:9000 ', 'http://127.0.0.1:9000'],
  ])('accepts %j as %j', (value, expected) => {
    expect(resolveApiBaseUrl(value, true)).toBe(expected)
    expect(resolveApiBaseUrl(value, false)).toBe(expected)
  })

  it.each([
    'api.example.com',
    'localhost:8000',
    '/api',
    'http:example.com',
    'https://',
    'http://localhost:99999',
    'ftp://example.com',
    'javascript:alert(1)',
  ])('rejects %j in every environment', (value) => {
    expect(() => resolveApiBaseUrl(value, true)).toThrow('not a valid URL')
    expect(() => resolveApiBaseUrl(value, false)).toThrow('not a valid URL')
  })

  it.each([
    'https://user:hunter2@example.com',
    'https://example.com?key=hunter2',
    'https://example.com#hunter2',
  ])('rejects unsupported parts without repeating them: %j', (value) => {
    expect(() => resolveApiBaseUrl(value, true)).toThrow('must not contain')
    expect(() => resolveApiBaseUrl(value, true)).not.toThrow('hunter2')
  })
})
