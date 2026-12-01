import type { RouteRecordRaw } from 'vue-router'

const auth = () => import('@/views/owner/OwnerAuthView.vue')
const listing = () => import('@/views/owner/OwnerListingView.vue')
const submission = () => import('@/views/owner/OwnerSubmissionView.vue')

export const ownerRoutes: RouteRecordRaw = {
  path: 'business',
  component: () => import('@/layouts/OwnerLayout.vue'),
  meta: { titleKey: 'owner.title' },
  children: [
    { path: '', redirect: { name: 'owner-dashboard' } },
    { path: 'login', name: 'owner-login', component: auth },
    { path: 'register', name: 'owner-register', component: auth },
    { path: 'verify-email', name: 'owner-verify', component: auth },
    { path: 'forgot-password', name: 'owner-forgot', component: auth },
    { path: 'reset-password', name: 'owner-reset', component: auth },
    {
      path: 'dashboard',
      name: 'owner-dashboard',
      component: () => import('@/views/owner/OwnerDashboardView.vue'),
      meta: { requiresOwner: true },
    },
    {
      path: 'profile',
      name: 'owner-profile',
      component: () => import('@/views/owner/OwnerProfileView.vue'),
      meta: { requiresOwner: true },
    },
    { path: 'listings/new', name: 'owner-new', component: listing, meta: { requiresOwner: true } },
    { path: 'listings/:id', name: 'owner-listing', component: listing, meta: { requiresOwner: true } },
    {
      path: 'submissions/:id',
      name: 'owner-submission',
      component: submission,
      meta: { requiresOwner: true },
    },
    {
      path: 'submissions/:id/edit',
      name: 'owner-edit',
      component: submission,
      meta: { requiresOwner: true },
    },
  ],
}
