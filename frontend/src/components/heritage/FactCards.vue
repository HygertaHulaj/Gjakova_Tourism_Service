<script setup lang="ts">
/** Cultural fact / architectural feature cards. Text only: no stock imagery stands in for real photographs. */
import type { Highlight } from '@/services/heritageApi'

withDefaults(defineProps<{ items: Highlight[]; label: string; tone?: 'plain' | 'warm' }>(), {
  tone: 'plain',
})
</script>

<template>
  <ul :aria-label="label" class="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
    <li
      v-for="(item, i) in items"
      :key="i"
      class="rounded-[var(--sn-radius-card)] border p-4"
      :class="tone === 'warm' ? 'border-ochre/30 bg-ochre-light' : 'border-stone bg-white'"
    >
      <p class="font-serif text-lg leading-snug font-bold">{{ item.title }}</p>
      <p v-if="item.detail" class="mt-1 text-walnut-soft">{{ item.detail }}</p>
      <p v-if="item.pages" class="mt-2 text-xs font-semibold tracking-wide text-ochre uppercase">
        {{ item.pages }}
      </p>
    </li>
  </ul>
</template>
