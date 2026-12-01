<script setup lang="ts">
import { ShieldAlert } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'
import AppButton from '@/components/ui/AppButton.vue'

const { t } = useI18n()
</script>

<template>
  <div class="max-w-xl">
    <ShieldAlert class="size-10 text-danger" aria-hidden="true" />
    <h1 class="mt-4 text-3xl">{{ t('admin.forbidden.title') }}</h1>
    <p class="mt-2 text-walnut-soft">{{ t('admin.forbidden.text') }}</p>
    <AppButton class="mt-8" variant="secondary" :to="{ name: 'admin-dashboard' }">{{
      t('admin.forbidden.back')
    }}</AppButton>
  </div>
</template>
