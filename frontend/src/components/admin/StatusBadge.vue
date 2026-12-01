<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import type { ContentStatus } from '@/types/api'

defineProps<{ status: ContentStatus }>()
const { t } = useI18n()

const STYLES: Record<ContentStatus, string> = {
  draft: 'bg-limestone-deep text-walnut ring-stone-dark',
  in_review: 'bg-ochre-light text-walnut ring-ochre',
  published: 'bg-erenik-light text-erenik-dark ring-erenik',
  archived: 'bg-white text-walnut-soft ring-stone',
}
</script>

<template>
  <span class="inline-flex rounded-md px-2 py-0.5 text-sm font-medium ring-1" :class="STYLES[status]">
    {{ t(`admin.status.${status}`) }}
  </span>
</template>
