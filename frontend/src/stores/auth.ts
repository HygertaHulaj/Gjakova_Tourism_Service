/**
 * Staff session state. The session itself lives in an httpOnly cookie; this store only knows *who* is signed in
 * (from /admin/auth/me) and keeps the CSRF token for the HTTP client. Nothing sensitive is put in localStorage.
 *
 * Permission checks here only decide what the UI shows. The backend checks every request again.
 */
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { adminApi } from '@/services/adminApi'
import { ApiError, setCsrfToken, setUnauthorizedHandler } from '@/services/http'
import type { StaffSession, StaffUser } from '@/types/api'

export type AuthStatus = 'unknown' | 'anonymous' | 'authenticated'

export const useAuthStore = defineStore('auth', () => {
  const user = ref<StaffUser | null>(null)
  const expiresAt = ref<string | null>(null)
  const status = ref<AuthStatus>('unknown')
  /** Set when the API reported that the session ended, so the login page can say so. */
  const endedReason = ref<string | null>(null)

  const isAuthenticated = computed(() => status.value === 'authenticated')
  const mustChangePassword = computed(() => user.value?.must_change_password ?? false)

  function can(...permissions: string[]): boolean {
    const granted = user.value?.permissions ?? []
    return permissions.every((p) => granted.includes(p))
  }

  function apply(session: StaffSession): void {
    user.value = session.user
    expiresAt.value = session.expires_at
    status.value = 'authenticated'
    endedReason.value = null
    setCsrfToken(session.csrf_token || null)
  }

  function clear(reason: string | null = null): void {
    user.value = null
    expiresAt.value = null
    status.value = 'anonymous'
    endedReason.value = reason
    setCsrfToken(null)
  }

  let pending: Promise<void> | null = null

  /** Loads the session once (router guard). A 401 simply means "not signed in". */
  function ensureLoaded(): Promise<void> {
    if (status.value !== 'unknown') return Promise.resolve()
    pending ??= adminApi
      .me()
      .then(apply)
      .catch((error: unknown) => {
        if (error instanceof ApiError && error.status === 401) clear()
        else {
          status.value = 'unknown' // server unreachable: try again on the next navigation
          throw error
        }
      })
      .finally(() => (pending = null))
    return pending
  }

  async function login(email: string, password: string): Promise<void> {
    apply(await adminApi.login(email, password))
  }

  async function logout(): Promise<void> {
    try {
      await adminApi.logout()
    } finally {
      clear()
    }
  }

  async function changePassword(currentPassword: string, newPassword: string): Promise<void> {
    await adminApi.changePassword(currentPassword, newPassword)
    apply(await adminApi.me())
  }

  setUnauthorizedHandler((error) => {
    if (status.value === 'authenticated') clear(error.code)
  })

  return {
    user,
    expiresAt,
    status,
    endedReason,
    isAuthenticated,
    mustChangePassword,
    can,
    ensureLoaded,
    login,
    logout,
    changePassword,
    clear,
  }
})
