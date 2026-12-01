import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { adminApi } from '@/services/adminApi'
import { ApiError } from '@/services/http'
import type { StaffSession } from '@/types/api'
import { useAuthStore } from './auth'

vi.mock('@/services/adminApi', () => ({
  adminApi: { login: vi.fn(), me: vi.fn(), logout: vi.fn(), changePassword: vi.fn() },
}))

const session = (overrides: Partial<StaffSession['user']> = {}): StaffSession => ({
  user: {
    id: '1',
    email: 'ana@example.org',
    full_name: 'Ana',
    roles: ['editor'],
    permissions: ['media.manage', 'places.edit'],
    must_change_password: false,
    ...overrides,
  },
  csrf_token: 'csrf',
  expires_at: '2026-11-14T20:00:00Z',
})

beforeEach(() => {
  setActivePinia(createPinia())
  vi.mocked(adminApi.me).mockReset()
  vi.mocked(adminApi.login).mockReset()
  vi.mocked(adminApi.logout).mockReset()
})

describe('auth store', () => {
  it('treats a 401 from /me as signed out', async () => {
    vi.mocked(adminApi.me).mockRejectedValue(new ApiError('not_authenticated', 'x', 401))
    const auth = useAuthStore()
    await auth.ensureLoaded()
    expect(auth.status).toBe('anonymous')
  })

  it('loads the session only once', async () => {
    vi.mocked(adminApi.me).mockResolvedValue(session())
    const auth = useAuthStore()
    await Promise.all([auth.ensureLoaded(), auth.ensureLoaded()])
    await auth.ensureLoaded()
    expect(adminApi.me).toHaveBeenCalledTimes(1)
    expect(auth.isAuthenticated).toBe(true)
  })

  it('stays unknown and rethrows when the server is unreachable', async () => {
    vi.mocked(adminApi.me).mockRejectedValue(new ApiError('network', 'down', null))
    const auth = useAuthStore()
    await expect(auth.ensureLoaded()).rejects.toMatchObject({ code: 'network' })
    expect(auth.status).toBe('unknown')
  })

  it('checks permissions for display', async () => {
    vi.mocked(adminApi.login).mockResolvedValue(session())
    const auth = useAuthStore()
    await auth.login('ana@example.org', 'pw')
    expect(auth.can('places.edit')).toBe(true)
    expect(auth.can('places.edit', 'users.manage')).toBe(false)
  })

  it('exposes the forced password change', async () => {
    vi.mocked(adminApi.login).mockResolvedValue(session({ must_change_password: true }))
    const auth = useAuthStore()
    await auth.login('ana@example.org', 'pw')
    expect(auth.mustChangePassword).toBe(true)
  })

  it('clears the session on logout even if the request fails', async () => {
    vi.mocked(adminApi.login).mockResolvedValue(session())
    vi.mocked(adminApi.logout).mockRejectedValue(new ApiError('network', 'down', null))
    const auth = useAuthStore()
    await auth.login('ana@example.org', 'pw')
    await auth.logout().catch(() => undefined)
    expect(auth.status).toBe('anonymous')
    expect(auth.user).toBeNull()
  })
})
