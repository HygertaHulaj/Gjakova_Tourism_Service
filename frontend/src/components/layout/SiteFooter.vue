<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import { currentLocale } from '@/i18n'
import BrandMark from './BrandMark.vue'

const { t } = useI18n()
const ownerLink = import.meta.env.DEV || import.meta.env.VITE_SHOW_OWNER_PORTAL === 'true'
</script>

<template>
  <footer class="inverse-surface mt-16 border-t-4 border-erenik bg-walnut text-limestone">
    <div class="content-shell flex flex-col gap-6 py-9 sm:flex-row sm:items-end sm:justify-between">
      <div class="max-w-md">
        <BrandMark :subtitle="t('app.municipality')" inverse />
        <p class="mt-3 text-sm text-limestone/80">{{ t('footer.about') }}</p>
      </div>
      <div class="flex flex-wrap gap-4">
        <RouterLink
          v-if="ownerLink"
          :to="{ name: 'owner-dashboard', params: { locale: currentLocale() } }"
          class="inline-flex min-h-11 items-center text-sm font-bold text-limestone underline underline-offset-4"
        >
          {{ t('owner.title') }}
        </RouterLink>
        <RouterLink
          :to="{ name: 'admin-login' }"
          class="inline-flex min-h-11 items-center text-sm font-bold text-limestone underline underline-offset-4"
        >
          {{ t('footer.staff') }}
        </RouterLink>
      </div>
    </div>
  </footer>
</template>
