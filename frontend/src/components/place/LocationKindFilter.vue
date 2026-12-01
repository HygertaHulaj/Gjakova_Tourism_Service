<script setup lang="ts">
import { useI18n } from 'vue-i18n'
import type { LocationKind } from '@/types/api'

defineProps<{ kind?: LocationKind }>()
const emit = defineEmits<{ change: [kind: LocationKind | undefined] }>()
const { t } = useI18n()
const options = [
  { label: 'all', value: undefined },
  { label: 'attractions', value: 'attraction' },
  { label: 'businesses', value: 'business' },
] as const
</script>

<template>
  <div role="group" :aria-label="t('locations.type')" class="flex w-full max-w-md items-stretch gap-1 rounded-full bg-white p-1 ring-1 ring-stone-dark">
    <button
      v-for="option in options"
      :key="option.label"
      type="button"
      class="min-h-10 flex-1 rounded-full px-2 text-sm leading-tight font-medium"
      :class="
        kind === option.value
          ? 'bg-erenik text-limestone shadow-sm'
          : 'text-walnut hover:bg-limestone-deep'
      "
      :aria-pressed="kind === option.value"
      @click="emit('change', option.value)"
    >
      {{ t('locations.' + option.label) }}
    </button>
  </div>
</template>
