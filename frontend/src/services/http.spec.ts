import type { AxiosAdapter, AxiosResponse, InternalAxiosRequestConfig } from 'axios'
import { AxiosError } from 'axios'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { setLocale } from '@/i18n'
import { ApiError, createHttpClient, setCsrfToken, setUnauthorizedHandler, toApiError } from './http'

/** A fake transport: records requests and answers with the given status/body. */
function fakeAdapter(status = 200, data: unknown = {}, headers: Record<string, string> = {}) {
  const seen: InternalAxiosRequestConfig[] = []
  const adapter: AxiosAdapter = async (config) => {
    seen.push(config)
    const response: AxiosResponse = { data, status, statusText: '', headers, config }
    if (status >= 400) {
      throw new AxiosError('failed', String(status), config, null, response)
    }
    return response
  }
  return { adapter, seen }
}

function client(status = 200, data: unknown = {}, headers: Record<string, string> = {}) {
  const fake = fakeAdapter(status, data, headers)
  const http = createHttpClient('/api')
  http.defaults.adapter = fake.adapter
  return { http, seen: fake.seen }
}

beforeEach(() => {
  setCsrfToken(null)
  document.cookie = 'sn_csrf=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/'
  setLocale('sq')
})
afterEach(() => setUnauthorizedHandler(null))

describe('http client', () => {
  it('uses the versioned API base and the interface language', async () => {
    const { http, seen } = client()
    setLocale('en')
    await http.get('/public/places')
    expect(seen[0]!.baseURL).toBe('/api/v1')
    expect(seen[0]!.headers.get('Accept-Language')).toBe('en')
    expect(seen[0]!.withCredentials).toBe(true)
  })

  it('sends the CSRF token on state-changing requests only', async () => {
    const { http, seen } = client()
    setCsrfToken('token-123')
    await http.get('/admin/auth/me')
    await http.post('/admin/auth/logout')
    await http.patch('/admin/users/1', {})
    expect(seen[0]!.headers.get('X-CSRF-Token')).toBeUndefined()
    expect(seen[1]!.headers.get('X-CSRF-Token')).toBe('token-123')
    expect(seen[2]!.headers.get('X-CSRF-Token')).toBe('token-123')
  })

  it('falls back to the readable csrf cookie after a reload', async () => {
    const { http, seen } = client()
    document.cookie = 'sn_csrf=from-cookie; path=/'
    await http.post('/admin/auth/logout')
    expect(seen[0]!.headers.get('X-CSRF-Token')).toBe('from-cookie')
  })

  it('normalises API errors with code and request id', async () => {
    const body = { error: { code: 'place_not_found', message: 'Place not found.', request_id: 'abc12345' } }
    const { http } = client(404, body)
    const error = await http.get('/public/places/x').catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({ code: 'place_not_found', status: 404, requestId: 'abc12345' })
  })

  it('uses the X-Request-ID header when the body has none', async () => {
    const { http } = client(502, '<html>bad gateway</html>', { 'x-request-id': 'hdr-98765432' })
    const error = (await http.get('/public/places').catch((e: unknown) => e)) as ApiError
    expect(error.code).toBe('unknown')
    expect(error.requestId).toBe('hdr-98765432')
  })

  it('reports network failures distinctly', () => {
    const error = toApiError(new AxiosError('Network Error', 'ERR_NETWORK'))
    expect(error.code).toBe('network')
    expect(error.isNetworkError).toBe(true)
  })

  it('notifies the auth store when an admin call returns 401, but not for login or public calls', async () => {
    const handler = vi.fn()
    setUnauthorizedHandler(handler)
    const expired = { error: { code: 'session_expired', message: 'ended' } }
    await client(401, expired)
      .http.get('/admin/users')
      .catch(() => undefined)
    await client(401, expired)
      .http.post('/admin/auth/login', {})
      .catch(() => undefined)
    await client(401, expired)
      .http.get('/public/places')
      .catch(() => undefined)
    expect(handler).toHaveBeenCalledTimes(1)
    expect(handler.mock.calls[0]![0]).toMatchObject({ code: 'session_expired' })
  })
})
