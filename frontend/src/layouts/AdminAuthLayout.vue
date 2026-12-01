<script setup lang="ts">
/** Staff sign-in and forced password change use the same work surface. */
import { useI18n } from 'vue-i18n'
import LanguageSwitcher from '@/components/layout/LanguageSwitcher.vue'
import BrandMark from '@/components/layout/BrandMark.vue'
import SkipLink from '@/components/layout/SkipLink.vue'

const { t } = useI18n()
</script>

<template>
  <div class="flex min-h-dvh flex-col bg-[radial-gradient(ellipse_at_80%_10%,#f1dbcf_0%,var(--sn-page)_51%)]">
    <SkipLink />
    <header
      class="content-shell flex min-h-20 items-center justify-between gap-2 border-b border-stone text-erenik-dark"
    >
      <BrandMark :subtitle="t('admin.title')" />
      <LanguageSwitcher class="shrink-0" />
    </header>
    <main
      id="main"
      tabindex="-1"
      class="mx-auto w-full max-w-lg flex-1 px-[var(--sn-gutter)] py-10 focus:outline-none sm:py-16"
    >
      <div class="work-surface border-t-4 border-t-erenik px-5 py-7 sm:p-9">
        <RouterView />
      </div>
    </main>
  </div>
</template>
