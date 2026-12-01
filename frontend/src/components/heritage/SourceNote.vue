<script setup lang="ts">
/** Where a text comes from, with catalogue pages, always shown next to heritage content. */
import { useI18n } from 'vue-i18n'

defineProps<{ label: string; pages?: string | null; url?: string | null; otherLanguage?: boolean }>()
const { t } = useI18n()
</script>

<template>
  <p class="mt-3 text-sm text-walnut-soft">
    <span v-if="otherLanguage" class="me-2 rounded bg-info-light px-1.5 py-0.5 text-info">{{
      t('heritage.otherLanguage')
    }}</span>
    {{ t('heritage.source') }}:
    <a v-if="url" :href="url" target="_blank" rel="noopener noreferrer" class="underline">{{ label }}</a>
    <template v-else>{{ label }}</template>
    <template v-if="pages">, {{ pages }}</template>
  </p>
</template>
