<script setup lang="ts">
import BottomNav from '@/components/layout/BottomNav.vue'
import SiteFooter from '@/components/layout/SiteFooter.vue'
import SiteHeader from '@/components/layout/SiteHeader.vue'
import SkipLink from '@/components/layout/SkipLink.vue'
</script>

<template>
  <div class="flex min-h-dvh flex-col pb-[var(--sn-visitor-nav)] lg:pb-0">
    <SkipLink />
    <SiteHeader class="sticky top-0 z-10" />
    <main id="main" tabindex="-1" class="flex-1 focus:outline-none">
      <RouterView />
    </main>
    <SiteFooter />
    <BottomNav />
  </div>
</template>
