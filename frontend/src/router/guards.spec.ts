import { describe, expect, it } from 'vitest'
import type { RouteLocationNormalized, RouteMeta } from 'vue-router'
import { adminGuard, safeRedirect, type AuthSnapshot } from './guards'

function route(name: string, fullPath: string, meta: RouteMeta): RouteLocationNormalized {
  return { name, fullPath, meta } as unknown as RouteLocationNormalized
}

const anonymous: AuthSnapshot = { isAuthenticated: false, mustChangePassword: false, can: () => false }
const editor: AuthSnapshot = {
  isAuthenticated: true,
  mustChangePassword: false,
  can: (...p) => p.every((x) => ['places.edit', 'media.manage'].includes(x)),
}
const temporary: AuthSnapshot = { ...editor, mustChangePassword: true }

const dashboard = route('admin-dashboard', '/admin', { requiresAuth: true })
const users = route('admin-users', '/admin/users', { requiresAuth: true, permission: ['users.manage'] })
const places = route('admin-places', '/admin/places', { requiresAuth: true, permission: ['places.edit'] })
const login = route('admin-login', '/admin/login', { guestOnly: true })
const password = route('admin-password', '/admin/password', { requiresAuth: true })

describe('adminGuard', () => {
  it('sends anonymous visitors to sign-in and remembers where they were going', () => {
    expect(adminGuard(users, anonymous)).toEqual({ name: 'admin-login', query: { redirect: '/admin/users' } })
    expect(adminGuard(dashboard, anonymous)).toEqual({ name: 'admin-login', query: {} })
  })

  it('lets anonymous visitors see the sign-in page', () => {
    expect(adminGuard(login, anonymous)).toBe(true)
  })

  it('keeps signed-in staff away from the sign-in page', () => {
    expect(adminGuard(login, editor)).toEqual({ name: 'admin-dashboard' })
    expect(adminGuard(login, temporary)).toEqual({ name: 'admin-password' })
  })

  it('forces a password change before anything else', () => {
    expect(adminGuard(dashboard, temporary)).toEqual({ name: 'admin-password' })
    expect(adminGuard(places, temporary)).toEqual({ name: 'admin-password' })
    expect(adminGuard(password, temporary)).toBe(true)
  })

  it('checks permissions', () => {
    expect(adminGuard(places, editor)).toBe(true)
    expect(adminGuard(users, editor)).toEqual({ name: 'admin-forbidden' })
  })

  it('accepts any one of several permissions', () => {
    const list = route('admin-places', '/admin/places', {
      requiresAuth: true,
      anyPermission: ['places.review', 'media.manage'],
    })
    const adminOnly: AuthSnapshot = { ...editor, can: (...p) => p.every((x) => x === 'users.manage') }
    expect(adminGuard(list, editor)).toBe(true) // has media.manage
    expect(adminGuard(list, adminOnly)).toEqual({ name: 'admin-forbidden' })
  })
})

describe('safeRedirect', () => {
  it.each([
    ['/admin/users', '/admin/users'],
    ['https://evil.example/admin', null],
    ['//evil.example', null],
    ['/sq/explore', null],
    [undefined, null],
    [['/admin'], null],
  ])('%s → %s', (input, expected) => {
    expect(safeRedirect(input)).toBe(expected)
  })
})
