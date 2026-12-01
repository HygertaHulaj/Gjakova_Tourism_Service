<script setup lang="ts">
import { Landmark } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'

defineProps<{ subtitle?: string; inverse?: boolean }>()
const { t } = useI18n()
</script>

<template>
  <span class="inline-flex min-w-0 items-center gap-2.5">
    <span
      class="grid size-10 shrink-0 place-items-center rounded-xl"
      :class="inverse ? 'bg-white/12 text-limestone' : 'bg-erenik text-white'"
      aria-hidden="true"
    >
      <Landmark class="size-5" :stroke-width="1.75" />
    </span>
    <span class="min-w-0">
      <span class="block font-serif text-[1.45rem] leading-none font-bold tracking-tight">{{
        t('app.name')
      }}</span>
      <span
        v-if="subtitle"
        class="mt-0.5 block text-xs leading-tight font-medium"
        :class="inverse ? 'text-limestone/75' : 'text-walnut-soft'"
      >
        {{ subtitle }}
      </span>
    </span>
  </span>
</template>
