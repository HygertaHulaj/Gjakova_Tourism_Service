<script setup lang="ts">
/** Two-option switch; each option is written in its own language so people can find theirs. */
import { useI18n } from 'vue-i18n'
import { SUPPORTED_LOCALES } from '@/i18n'
import { useLocaleRoute } from '@/composables/useLocaleRoute'

defineProps<{ tone?: 'light' | 'dark' }>()
const { t, locale } = useI18n()
const { switchLocale } = useLocaleRoute()
</script>

<template>
  <div
    role="group"
    :aria-label="t('language.label')"
    class="flex items-center gap-0.5 rounded-full border p-0.5 text-xs"
    :class="tone === 'dark' ? 'border-white/20 bg-white/5' : 'border-stone bg-white'"
  >
    <button
      v-for="code in SUPPORTED_LOCALES"
      :key="code"
      type="button"
      :lang="code"
      :aria-pressed="locale === code"
      class="min-h-11 min-w-11 rounded-full px-2 font-bold transition-colors"
      :class="
        locale === code
          ? tone === 'dark'
            ? 'bg-limestone text-erenik-dark'
            : 'bg-erenik text-limestone'
          : tone === 'dark'
            ? 'text-limestone hover:bg-erenik'
            : 'text-erenik hover:bg-erenik-light'
      "
      @click="switchLocale(code)"
    >
      {{ t(`language.${code}`) }}
    </button>
  </div>
</template>
