<script setup lang="ts">
/**
 * Expandable exhibit / section information: a native disclosure (keyboard and screen-reader friendly without
 * extra scripting). The summary line stays visible; details, highlights and the source open on demand.
 */
import FactCards from './FactCards.vue'
import SourceNote from './SourceNote.vue'
import type { StorySection } from '@/services/heritageApi'

defineProps<{ section: StorySection; open?: boolean; otherLanguage?: boolean; itemsLabel: string }>()
</script>

<template>
  <details
    class="group rounded-[var(--sn-radius-card)] border border-stone bg-white p-4 open:shadow-[var(--sn-shadow-card)] sm:p-5"
    :open="open"
  >
    <summary class="flex min-h-11 cursor-pointer list-none items-center justify-between gap-3">
      <span class="font-serif text-xl font-bold">{{ section.title }}</span>
      <span
        class="flex size-8 shrink-0 items-center justify-center rounded-full bg-limestone-deep text-erenik transition-transform group-open:rotate-45"
        aria-hidden="true"
        >+</span
      >
    </summary>
    <p class="mt-3 max-w-prose whitespace-pre-line">{{ section.body }}</p>
    <FactCards
      v-if="section.highlights.length"
      class="mt-4"
      :items="section.highlights"
      :label="itemsLabel"
    />
    <SourceNote
      :label="section.source_label"
      :pages="section.source_pages"
      :url="section.source_url"
      :other-language="otherLanguage"
    />
  </details>
</template>
