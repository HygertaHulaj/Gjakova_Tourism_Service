<script setup lang="ts">
import { useI18n } from 'vue-i18n'

const { t } = useI18n()
</script>

<template>
  <span
    class="inline-flex items-center rounded-sm bg-ochre-light px-1.5 py-0.5 text-sm font-medium text-walnut"
    :title="t('common.demoHint')"
  >
    {{ t('common.demo') }}
  </span>
</template>
