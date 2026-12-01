<script setup lang="ts">
/** Historical timeline: an ordered list of dated moments (from a section's highlights). Reusable for any landmark. */
import type { Highlight } from '@/services/heritageApi'

defineProps<{ items: Highlight[]; label: string }>()
</script>

<template>
  <ol :aria-label="label" class="relative ms-2 space-y-5 border-s-2 border-ochre/50 ps-6">
    <li v-for="(item, i) in items" :key="i" class="relative">
      <span
        class="absolute -start-[1.95rem] top-1 size-3.5 rounded-full border-2 border-limestone bg-ochre"
        aria-hidden="true"
      />
      <p class="font-serif text-lg font-bold text-erenik">{{ item.title }}</p>
      <p v-if="item.detail" class="text-walnut">{{ item.detail }}</p>
      <p v-if="item.pages" class="text-sm text-walnut-soft">{{ item.pages }}</p>
    </li>
  </ol>
</template>
