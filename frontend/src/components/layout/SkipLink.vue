<script setup lang="ts">
import { useI18n } from 'vue-i18n'

const { t } = useI18n()
</script>

<template>
  <a
    href="#main"
    class="sr-only z-50 rounded-md bg-walnut px-4 py-2 text-limestone focus:not-sr-only focus:fixed focus:top-2 focus:left-2"
  >
    {{ t('a11y.skipToContent') }}
  </a>
</template>
