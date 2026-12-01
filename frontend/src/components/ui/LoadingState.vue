<script setup lang="ts">
import { LoaderCircle } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'

defineProps<{ label?: string }>()
const { t } = useI18n()
</script>

<template>
  <p role="status" class="flex items-center gap-2 py-6 text-walnut-soft">
    <LoaderCircle class="size-5 animate-spin text-erenik" aria-hidden="true" />
    {{ label ?? t('common.loading') }}
  </p>
</template>
