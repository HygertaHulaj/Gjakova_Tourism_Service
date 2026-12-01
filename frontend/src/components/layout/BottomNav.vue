<script setup lang="ts">
/** Phones only. The header navigation takes over on larger screens. */
import { useI18n } from 'vue-i18n'
import { useLocaleRoute } from '@/composables/useLocaleRoute'
import { PUBLIC_NAV } from './publicNav'

const { t } = useI18n()
const { to } = useLocaleRoute()
</script>

<template>
  <nav
    :aria-label="t('a11y.mainNav')"
    class="fixed inset-x-0 bottom-0 z-20 border-t border-stone bg-limestone/95 pb-[env(safe-area-inset-bottom)] shadow-[0_-6px_24px_#43292012] backdrop-blur-lg lg:hidden"
  >
    <ul class="mx-auto grid max-w-xl grid-cols-5 px-1">
      <li v-for="item in PUBLIC_NAV" :key="item.name">
        <RouterLink
          :to="to(item.name)"
          class="group flex min-h-[4.25rem] flex-col items-center justify-center gap-0.5 px-0.5 text-center text-[0.73rem] leading-tight font-bold text-walnut-soft"
          active-class="is-current text-erenik!"
        >
          <span
            class="grid h-7 w-10 place-items-center rounded-full group-hover:bg-limestone-deep group-[.is-current]:bg-erenik-light"
          >
            <component :is="item.icon" class="size-[1.1rem]" aria-hidden="true" />
          </span>
          {{ t(item.labelKey) }}
        </RouterLink>
      </li>
    </ul>
  </nav>
</template>
