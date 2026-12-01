/**
 * The single Axios client for the StackNova API.
 *
 * - Same-origin `/api/v1` (Vite proxy in development, nginx in production), so the session cookie is first-party
 *   and is sent automatically. The session token itself is never visible to JavaScript (httpOnly cookie).
 * - State-changing requests carry `X-CSRF-Token` (ADR-29). The token comes from the login / `me` response, with
 *   the readable `sn_csrf` cookie as a fallback after a page reload.
 * - Every failure is normalised to `ApiError`, which carries the backend's stable error `code` and `request_id`.
 * - `Accept-Language` follows the interface language. Public calls also send `?lang` explicitly (ADR-27).
 */
import axios, { AxiosError, type AxiosInstance, type InternalAxiosRequestConfig } from 'axios'
import { currentLocale } from '@/i18n'
import type { ApiErrorBody } from '@/types/api'

export const CSRF_HEADER = 'X-CSRF-Token'
const CSRF_COOKIE = 'sn_csrf'
const UNSAFE_METHODS = new Set(['post', 'put', 'patch', 'delete'])

export class ApiError extends Error {
  constructor(
    readonly code: string,
    message: string,
    readonly status: number | null,
    readonly requestId: string | null = null,
    readonly details: unknown = null,
  ) {
    super(message)
    this.name = 'ApiError'
  }

  get isNetworkError(): boolean {
    return this.status === null
  }
}

let csrfToken: string | null = null

export function setCsrfToken(token: string | null): void {
  csrfToken = token
}

function csrfFromCookie(): string | null {
  if (typeof document === 'undefined') return null
  const match = document.cookie.split('; ').find((part) => part.startsWith(`${CSRF_COOKIE}=`))
  return match ? decodeURIComponent(match.slice(CSRF_COOKIE.length + 1)) : null
}

export function toApiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error
  if (axios.isAxiosError(error)) {
    const axiosError = error as AxiosError<ApiErrorBody>
    const response = axiosError.response
    if (!response) return new ApiError('network', axiosError.message, null)
    const body = response.data?.error
    const requestId = body?.request_id ?? (response.headers?.['x-request-id'] as string | undefined) ?? null
    return new ApiError(
      body?.code ?? 'unknown',
      body?.message ?? `HTTP ${response.status}`,
      response.status,
      requestId,
      body?.details ?? null,
    )
  }
  return new ApiError('unknown', error instanceof Error ? error.message : String(error), null)
}

type UnauthorizedHandler = (error: ApiError) => void
let onUnauthorized: UnauthorizedHandler | null = null

/** The auth store registers this: an admin call answered with 401 means the session has ended. */
export function setUnauthorizedHandler(handler: UnauthorizedHandler | null): void {
  onUnauthorized = handler
}

export function createHttpClient(
  baseURL = import.meta.env.VITE_API_BASE_URL ?? '/api',
  owner?: { csrf: () => string | null; unauthorized: UnauthorizedHandler },
): AxiosInstance {
  const client = axios.create({ baseURL: `${baseURL}/v1`, timeout: 15_000, withCredentials: true })

  client.interceptors.request.use((config: InternalAxiosRequestConfig) => {
    config.headers.set('Accept-Language', currentLocale())
    if (UNSAFE_METHODS.has((config.method ?? 'get').toLowerCase())) {
      const token = owner ? owner.csrf() : (csrfToken ?? csrfFromCookie())
      if (token) config.headers.set(CSRF_HEADER, token)
    }
    return config
  })

  client.interceptors.response.use(undefined, (error: unknown) => {
    const apiError = toApiError(error)
    const url = axios.isAxiosError(error) ? (error.config?.url ?? '') : ''
    const prefix = owner ? '/owner' : '/admin'
    if (apiError.status === 401 && url.startsWith(prefix) && url !== prefix + '/auth/login') {
      if (owner) owner.unauthorized(apiError)
      else onUnauthorized?.(apiError)
    }
    return Promise.reject(apiError)
  })

  return client
}

export const http = createHttpClient()
