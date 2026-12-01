/**
 * Routes.
 *
 * Public pages are prefixed with the language (ADR-6): /sq/..., /en/... A path without a prefix is redirected to
 * the visitor's preferred language, so shared links like /explore still work.
 * The admin area lives under /admin (no prefix; it uses the saved language preference).
 */
import { nextTick } from 'vue'
import { createRouter, createWebHistory, type RouteRecordRaw, type Router } from 'vue-router'
import { i18n, isSupportedLocale, preferredLocale, setLocale } from '@/i18n'
import { useAuthStore } from '@/stores/auth'
import { CONTENT_PERMISSIONS, KNOWLEDGE_PERMISSIONS } from './access'
import { adminGuard } from './guards'
import { useOwnerAuth } from '@/stores/ownerAuth'
import { ownerRoutes } from './owner'

declare module 'vue-router' {
  interface RouteMeta {
    /** i18n key of the page title. */
    titleKey?: string
    requiresAuth?: boolean
    guestOnly?: boolean
    requiresOwner?: boolean
    /** All of these permissions are required (the API checks again). */
    permission?: string[]
    /** At least one of these permissions is required. */
    anyPermission?: string[]
  }
}

const LOCALE_PATTERN = 'sq|en'

export const routes: RouteRecordRaw[] = [
  { path: '/', redirect: () => `/${preferredLocale()}` },

  {
    path: `/:locale(${LOCALE_PATTERN})`,
    component: () => import('@/layouts/PublicLayout.vue'),
    children: [
      ownerRoutes,
      { path: '', name: 'home', component: () => import('@/views/public/HomeView.vue') },
      {
        path: 'explore',
        name: 'explore',
        component: () => import('@/views/public/ExploreView.vue'),
        meta: { titleKey: 'nav.explore' },
      },
      {
        path: 'events',
        name: 'events',
        component: () => import('@/views/public/EventsView.vue'),
        meta: { titleKey: 'events.title' },
      },
      {
        path: 'events/:slug',
        name: 'event',
        component: () => import('@/views/public/EventsView.vue'),
        meta: { titleKey: 'events.title' },
      },
      {
        path: 'festivals/:series',
        name: 'festival',
        component: () => import('@/views/public/FestivalView.vue'),
        meta: { titleKey: 'festival.kicker' },
      },
      {
        path: 'map',
        name: 'map',
        component: () => import('@/views/public/MapView.vue'),
        meta: { titleKey: 'nav.map' },
      },
      {
        path: 'plan',
        name: 'plan',
        component: () => import('@/views/public/PlanView.vue'),
        meta: { titleKey: 'nav.plan' },
      },
      {
        path: 'ask',
        name: 'ask',
        component: () => import('@/views/public/AskView.vue'),
        meta: { titleKey: 'nav.ask' },
      },
      {
        path: 'places/:slug',
        name: 'place',
        component: () => import('@/views/public/PlaceView.vue'),
        meta: { titleKey: 'nav.explore' },
      },
      {
        path: 'tours',
        name: 'tours',
        component: () => import('@/views/public/ToursView.vue'),
        meta: { titleKey: 'tours.title' },
      },
      {
        path: 'tours/:slug/navigate',
        name: 'tour-navigate',
        component: () => import('@/views/public/TourNavigateView.vue'),
        meta: { titleKey: 'navigate.title' },
      },
      {
        path: 'tours/:slug',
        name: 'tour',
        component: () => import('@/views/public/TourView.vue'),
        meta: { titleKey: 'tours.title' },
      },
      {
        path: 'places/:slug/heritage',
        name: 'heritage',
        component: () => import('@/views/public/HeritageView.vue'),
        meta: { titleKey: 'heritage.title' },
      },
      {
        path: ':pathMatch(.*)*',
        name: 'not-found',
        component: () => import('@/views/public/NotFoundView.vue'),
        meta: { titleKey: 'notFound.title' },
      },
    ],
  },

  // Printed QR codes: language-neutral, resolved to the place page in the visitor's language.
  {
    path: '/q/:code',
    component: () => import('@/layouts/PublicLayout.vue'),
    children: [{ path: '', name: 'qr', component: () => import('@/views/public/QrView.vue') }],
  },

  // Sign-in pages use their own quiet layout; each is its own record so /admin itself is unambiguous.
  {
    path: '/admin/login',
    component: () => import('@/layouts/AdminAuthLayout.vue'),
    children: [
      {
        path: '',
        name: 'admin-login',
        component: () => import('@/views/admin/LoginView.vue'),
        meta: { guestOnly: true, titleKey: 'admin.signIn.title' },
      },
    ],
  },
  {
    path: '/admin/password',
    component: () => import('@/layouts/AdminAuthLayout.vue'),
    children: [
      {
        path: '',
        name: 'admin-password',
        component: () => import('@/views/admin/ChangePasswordView.vue'),
        meta: { requiresAuth: true, titleKey: 'admin.password.title' },
      },
    ],
  },
  {
    path: '/admin',
    component: () => import('@/layouts/AdminLayout.vue'),
    meta: { requiresAuth: true },
    children: [
      {
        path: '',
        name: 'admin-dashboard',
        component: () => import('@/views/admin/DashboardView.vue'),
        meta: { requiresAuth: true, titleKey: 'admin.nav.dashboard' },
      },
      {
        path: 'places',
        name: 'admin-places',
        component: () => import('@/views/admin/PlacesListView.vue'),
        meta: { requiresAuth: true, anyPermission: CONTENT_PERMISSIONS, titleKey: 'admin.places.title' },
      },
      {
        path: 'places/new',
        name: 'admin-place-new',
        component: () => import('@/views/admin/PlaceEditView.vue'),
        meta: { requiresAuth: true, permission: ['places.edit'], titleKey: 'admin.editor.newTitle' },
      },
      {
        path: 'places/:id([0-9a-f-]{36})',
        name: 'admin-place',
        component: () => import('@/views/admin/PlaceEditView.vue'),
        meta: { requiresAuth: true, anyPermission: CONTENT_PERMISSIONS, titleKey: 'admin.places.title' },
      },
      {
        path: 'qr',
        name: 'admin-qr',
        component: () => import('@/views/admin/QrCodesView.vue'),
        meta: { requiresAuth: true, permission: ['qr.manage'], titleKey: 'qr.admin.title' },
      },
      {
        path: 'business-requests',
        name: 'admin-business-requests',
        component: () => import('@/views/admin/BusinessRequestsView.vue'),
        meta: { requiresAuth: true, permission: ['businesses.review'], titleKey: 'businessReview.title' },
      },
      {
        path: 'business-requests/:id',
        name: 'admin-business-request',
        component: () => import('@/views/admin/BusinessReviewView.vue'),
        meta: { requiresAuth: true, permission: ['businesses.review'], titleKey: 'businessReview.title' },
      },
      {
        path: 'businesses',
        name: 'admin-businesses',
        component: () => import('@/views/admin/BusinessRequestsView.vue'),
        meta: { requiresAuth: true, permission: ['businesses.review'], titleKey: 'businessReview.title' },
      },
      {
        path: 'businesses/:id',
        name: 'admin-business',
        component: () => import('@/views/admin/BusinessReviewView.vue'),
        meta: { requiresAuth: true, permission: ['businesses.review'], titleKey: 'businessReview.title' },
      },
      {
        path: 'events',
        name: 'admin-events',
        component: () => import('@/views/admin/EventsAdminView.vue'),
        meta: {
          requiresAuth: true,
          anyPermission: ['events.edit', 'events.review'],
          titleKey: 'events.title',
        },
      },
      {
        path: 'events/new',
        name: 'admin-event-new',
        component: () => import('@/views/admin/EventsAdminView.vue'),
        meta: { requiresAuth: true, permission: ['events.edit'], titleKey: 'events.title' },
      },
      {
        path: 'events/:id',
        name: 'admin-event',
        component: () => import('@/views/admin/EventsAdminView.vue'),
        meta: {
          requiresAuth: true,
          anyPermission: ['events.edit', 'events.review'],
          titleKey: 'events.title',
        },
      },
      {
        path: 'knowledge',
        name: 'admin-knowledge',
        component: () => import('@/views/admin/KnowledgeView.vue'),
        meta: { requiresAuth: true, anyPermission: KNOWLEDGE_PERMISSIONS, titleKey: 'knowledge.title' },
      },
      {
        path: 'tours',
        name: 'admin-tours',
        component: () => import('@/views/admin/ToursAdminView.vue'),
        meta: {
          requiresAuth: true,
          anyPermission: ['places.edit', 'places.review'],
          titleKey: 'toursAdmin.title',
        },
      },
      {
        path: 'content-review',
        name: 'admin-content-review',
        component: () => import('@/views/admin/ContentReviewView.vue'),
        meta: {
          requiresAuth: true,
          anyPermission: ['places.edit', 'places.review'],
          titleKey: 'contentReview.title',
        },
      },
      {
        path: 'staff',
        name: 'admin-staff',
        component: () => import('@/views/admin/StaffAccountsView.vue'),
        meta: { requiresAuth: true, permission: ['users.manage'], titleKey: 'staffUi.accounts' },
      },
      {
        path: 'activity',
        name: 'admin-activity',
        component: () => import('@/views/admin/ActivityView.vue'),
        meta: { requiresAuth: true, permission: ['audit.read'], titleKey: 'staffUi.activity' },
      },
      {
        path: 'forbidden',
        name: 'admin-forbidden',
        component: () => import('@/views/admin/ForbiddenView.vue'),
        meta: { requiresAuth: true, titleKey: 'admin.forbidden.title' },
      },
    ],
  },

  // Anything else: assume a public path without a language prefix.
  { path: '/:pathMatch(.*)*', redirect: (to) => `/${preferredLocale()}${to.path}` },
]

export function installGuards(router: Router): void {
  router.beforeEach(async (to) => {
    if (isSupportedLocale(to.params.locale)) setLocale(to.params.locale)

    if (to.meta.requiresOwner) {
      const owner = useOwnerAuth()
      try {
        await owner.ensure()
      } catch {
        return { name: 'owner-login', params: { locale: to.params.locale } }
      }
      if (!owner.user) return { name: 'owner-login', params: { locale: to.params.locale } }
    }

    if (to.path.startsWith('/admin')) {
      const auth = useAuthStore()
      try {
        await auth.ensureLoaded()
      } catch {
        // Server unreachable: treat as signed out; the login page shows the connection error when used.
      }
      return adminGuard(to, auth)
    }
    return true
  })

  router.afterEach((to, from, failure) => {
    if (failure) return
    const t = i18n.global.t
    const page = to.meta.titleKey ? t(to.meta.titleKey) : null
    document.title = page ? `${page} – ${t('app.name')}` : t('app.name')
    if (to.path !== from.path) {
      void nextTick(() => document.getElementById('main')?.focus({ preventScroll: true }))
    }
  })
}

export function createAppRouter(): Router {
  const router = createRouter({
    history: createWebHistory(import.meta.env.BASE_URL),
    routes,
    scrollBehavior: (_to, _from, saved) => saved ?? { top: 0 },
  })
  installGuards(router)
  return router
}

export const router = createAppRouter()
