<script setup lang="ts">
/**
 * Staff workspace. Sidebar on wide screens, a top bar with a drawer on phones.
 * Navigation items are filtered by permission (display only; the API enforces access).
 */
import {
  BookOpenText,
  FileSearch,
  Route,
  BriefcaseBusiness,
  CalendarDays,
  ClipboardList,
  LayoutDashboard,
  LogOut,
  MapPinned,
  Menu,
  QrCode,
  Users,
  X,
} from 'lucide-vue-next'
import { computed, nextTick, ref, watch, type Component } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import LanguageSwitcher from '@/components/layout/LanguageSwitcher.vue'
import BrandMark from '@/components/layout/BrandMark.vue'
import SkipLink from '@/components/layout/SkipLink.vue'
import { CONTENT_PERMISSIONS, KNOWLEDGE_PERMISSIONS } from '@/router/access'
import { useAuthStore } from '@/stores/auth'

const { t } = useI18n()
const auth = useAuthStore()
const router = useRouter()
const route = useRoute()
const menuOpen = ref(false)
const menuToggle = ref<HTMLButtonElement | null>(null)
const sidebar = ref<HTMLElement | null>(null)
const signingOut = ref(false)

interface NavItem {
  name: string
  labelKey: string
  icon: Component
  /** Shown if the user holds at least one of these. */
  anyPermission?: string[]
}
// Places, media, QR codes, users and audit log are added here as their phases are delivered.
const ALL_ITEMS: NavItem[] = [
  { name: 'admin-dashboard', labelKey: 'admin.nav.dashboard', icon: LayoutDashboard },
  { name: 'admin-places', labelKey: 'admin.nav.places', icon: MapPinned, anyPermission: CONTENT_PERMISSIONS },
  {
    name: 'admin-business-requests',
    labelKey: 'businessReview.title',
    icon: BriefcaseBusiness,
    anyPermission: ['businesses.review'],
  },
  {
    name: 'admin-events',
    labelKey: 'events.title',
    icon: CalendarDays,
    anyPermission: ['events.edit', 'events.review'],
  },
  { name: 'admin-qr', labelKey: 'admin.nav.qr', icon: QrCode, anyPermission: ['qr.manage'] },
  { name: 'admin-staff', labelKey: 'staffUi.accounts', icon: Users, anyPermission: ['users.manage'] },
  {
    name: 'admin-activity',
    labelKey: 'staffUi.activity',
    icon: ClipboardList,
    anyPermission: ['audit.read'],
  },
  {
    name: 'admin-knowledge',
    labelKey: 'admin.nav.knowledge',
    icon: BookOpenText,
    anyPermission: KNOWLEDGE_PERMISSIONS,
  },
  {
    name: 'admin-tours',
    labelKey: 'toursAdmin.nav',
    icon: Route,
    anyPermission: ['places.edit', 'places.review'],
  },
  {
    name: 'admin-content-review',
    labelKey: 'contentReview.nav',
    icon: FileSearch,
    anyPermission: ['places.edit', 'places.review'],
  },
]
const items = computed(() =>
  ALL_ITEMS.filter((item) => !item.anyPermission || item.anyPermission.some((p) => auth.can(p))),
)

watch(
  () => route.fullPath,
  () => (menuOpen.value = false),
)

async function toggleMenu() {
  menuOpen.value = !menuOpen.value
  if (menuOpen.value) {
    await nextTick()
    sidebar.value?.querySelector<HTMLElement>('nav a')?.focus()
  }
}

function closeMenu(event: KeyboardEvent) {
  if (!menuOpen.value) return
  event.stopPropagation()
  menuOpen.value = false
  menuToggle.value?.focus()
}

// If the API reports the session ended (e.g. idle timeout), go to sign-in and say why.
watch(
  () => auth.status,
  (status) => {
    if (status === 'anonymous') void router.push({ name: 'admin-login', query: { redirect: route.fullPath } })
  },
)

async function signOut() {
  signingOut.value = true
  try {
    await auth.logout()
  } finally {
    signingOut.value = false
  }
}
</script>

<template>
  <div class="min-h-dvh bg-limestone lg:flex" @keydown.esc="closeMenu">
    <SkipLink />

    <!-- Phone top bar -->
    <div
      class="inverse-surface sticky top-0 z-20 flex items-center justify-between gap-3 bg-walnut px-[var(--sn-gutter)] py-2 text-limestone lg:hidden"
    >
      <RouterLink :to="{ name: 'admin-dashboard' }" class="inline-flex min-h-11 items-center">
        <BrandMark :subtitle="t('admin.title')" inverse />
      </RouterLink>
      <button
        ref="menuToggle"
        type="button"
        class="flex size-11 shrink-0 items-center justify-center rounded-xl border border-white/18 bg-white/8 hover:bg-erenik"
        :aria-expanded="menuOpen"
        aria-controls="admin-sidebar"
        :aria-label="menuOpen ? t('a11y.closeMenu') : t('a11y.openMenu')"
        @click="toggleMenu"
      >
        <component :is="menuOpen ? X : Menu" class="size-6" aria-hidden="true" />
      </button>
    </div>

    <aside
      id="admin-sidebar"
      ref="sidebar"
      class="inverse-surface flex-col border-e border-black/10 bg-walnut text-limestone lg:sticky lg:top-0 lg:flex lg:h-dvh lg:w-60 lg:shrink-0 lg:overflow-y-auto xl:w-64"
      :class="menuOpen ? 'flex' : 'hidden'"
    >
      <div class="hidden px-5 pt-7 pb-6 lg:block">
        <RouterLink :to="{ name: 'admin-dashboard' }" class="inline-flex min-h-11 items-center">
          <BrandMark :subtitle="t('admin.title')" inverse />
        </RouterLink>
      </div>

      <nav :aria-label="t('a11y.adminNav')" class="flex-1 px-3 py-2">
        <ul class="flex flex-col gap-1">
          <li v-for="item in items" :key="item.name">
            <RouterLink
              :to="{ name: item.name }"
              class="flex min-h-11 items-center gap-2.5 rounded-xl border border-transparent px-3 text-sm font-medium text-limestone/90 transition-colors hover:bg-white/10 hover:text-white"
              active-class="border-white/12 bg-erenik text-white! font-bold"
            >
              <component :is="item.icon" class="size-4 shrink-0" aria-hidden="true" />
              {{ t(item.labelKey) }}
            </RouterLink>
          </li>
        </ul>
      </nav>

      <div class="flex flex-col gap-3 border-t border-white/15 px-5 py-4">
        <LanguageSwitcher tone="dark" />
        <div v-if="auth.user" class="text-sm">
          <p class="font-bold break-words">{{ auth.user.full_name }}</p>
          <p class="break-all text-limestone/80">{{ auth.user.email }}</p>
        </div>
        <button
          type="button"
          class="flex min-h-11 items-center gap-2 rounded-md px-3 hover:bg-erenik disabled:opacity-60"
          :disabled="signingOut"
          @click="signOut"
        >
          <LogOut class="size-5" aria-hidden="true" />
          {{ t('admin.signOut') }}
        </button>
      </div>
    </aside>

    <main id="main" tabindex="-1" class="min-w-0 flex-1 py-6 focus:outline-none sm:py-9">
      <div class="content-shell">
        <RouterView />
      </div>
    </main>
  </div>
</template>
