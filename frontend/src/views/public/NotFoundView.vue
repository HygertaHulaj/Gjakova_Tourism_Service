<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import AppButton from '@/components/ui/AppButton.vue'
import { useLocaleRoute } from '@/composables/useLocaleRoute'

const { t } = useI18n()
const { to } = useLocaleRoute()
</script>

<template>
  <section class="mx-auto max-w-2xl px-4 py-16 sm:px-6">
    <h1 class="text-3xl">{{ t('notFound.title') }}</h1>
    <p class="mt-3 text-lg text-walnut-soft">{{ t('notFound.text') }}</p>
    <AppButton class="mt-8" :to="to('home')">{{ t('notFound.home') }}</AppButton>
  </section>
</template>
