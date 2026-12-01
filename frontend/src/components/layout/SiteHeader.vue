<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { useLocaleRoute } from '@/composables/useLocaleRoute'
import LanguageSwitcher from './LanguageSwitcher.vue'
import BrandMark from './BrandMark.vue'
import { PUBLIC_NAV } from './publicNav'

const { t } = useI18n()
const { to } = useLocaleRoute()
</script>

<template>
  <header
    class="border-b border-stone bg-limestone/95 backdrop-blur-lg supports-[backdrop-filter]:bg-limestone/90"
  >
    <div class="content-shell flex min-h-16 items-center justify-between gap-2 py-2 lg:gap-5">
      <RouterLink :to="to('home')" class="inline-flex min-h-11 min-w-0 items-center text-erenik-dark">
        <BrandMark :subtitle="t('app.municipality')" />
      </RouterLink>

      <nav :aria-label="t('a11y.mainNav')" class="hidden lg:block">
        <ul class="flex gap-0.5 rounded-full border border-stone bg-white p-1 shadow-xs">
          <li v-for="item in PUBLIC_NAV" :key="item.name">
            <RouterLink
              :to="to(item.name)"
              class="flex min-h-11 items-center gap-1.5 rounded-full px-3 text-sm font-bold text-walnut-soft transition-colors hover:bg-limestone-deep hover:text-walnut xl:px-4"
              active-class="bg-erenik-light text-erenik!"
            >
              <component :is="item.icon" class="size-4 shrink-0" aria-hidden="true" />
              {{ t(item.labelKey) }}
            </RouterLink>
          </li>
        </ul>
      </nav>

      <LanguageSwitcher class="shrink-0" />
    </div>
  </header>
</template>
