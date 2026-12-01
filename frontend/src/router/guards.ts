/**
 * Admin navigation rules as a pure function (unit-tested without a router or a server).
 * These only decide which page to show; the API enforces permissions independently.
 */
import type { RouteLocationNormalized, RouteLocationRaw } from 'vue-router'

export interface AuthSnapshot {
  isAuthenticated: boolean
  mustChangePassword: boolean
  can: (...permissions: string[]) => boolean
}

export function adminGuard(to: RouteLocationNormalized, auth: AuthSnapshot): true | RouteLocationRaw {
  if (to.meta.guestOnly && auth.isAuthenticated) {
    return { name: auth.mustChangePassword ? 'admin-password' : 'admin-dashboard' }
  }
  if (to.meta.requiresAuth && !auth.isAuthenticated) {
    return { name: 'admin-login', query: to.fullPath !== '/admin' ? { redirect: to.fullPath } : {} }
  }
  if (
    auth.isAuthenticated &&
    auth.mustChangePassword &&
    to.name !== 'admin-password' &&
    to.meta.requiresAuth
  ) {
    return { name: 'admin-password' }
  }
  if (to.meta.permission && !auth.can(...to.meta.permission)) {
    return { name: 'admin-forbidden' }
  }
  if (to.meta.anyPermission && !to.meta.anyPermission.some((p) => auth.can(p))) {
    return { name: 'admin-forbidden' }
  }
  return true
}

/** Only same-site admin paths are accepted as post-login redirects (no open redirect). */
export function safeRedirect(value: unknown): string | null {
  return typeof value === 'string' && value.startsWith('/admin') && !value.startsWith('//') ? value : null
}
