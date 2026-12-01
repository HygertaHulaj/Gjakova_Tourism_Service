<script setup lang="ts">
/**
 * Browseable collections (crafts, artifacts, textiles, household objects) with related-object navigation.
 * Tabs follow the ARIA tabs pattern (arrow keys move between collections); within a collection the visitor
 * steps through objects with Previous / Next. Only objects named in approved text are shown.
 */
import { ChevronLeft, ChevronRight } from 'lucide-vue-next'
import { computed, nextTick, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import SourceNote from './SourceNote.vue'
import type { StorySection } from '@/services/heritageApi'

const props = defineProps<{ sections: StorySection[]; pageLocale: string }>()
const { t } = useI18n()
const active = ref(0)
const item = ref(0)
const tabs = ref<HTMLButtonElement[]>([])
const current = computed(() => props.sections[active.value] ?? props.sections[0])
const objects = computed(() => current.value?.highlights ?? [])
watch(active, () => (item.value = 0))
watch(
  () => props.sections.length,
  () => (active.value = 0),
)

async function move(step: number) {
  const n = props.sections.length
  active.value = (active.value + step + n) % n
  await nextTick()
  tabs.value[active.value]?.focus()
}
</script>

<template>
  <div v-if="current">
    <div
      role="tablist"
      :aria-label="t('heritage.collectionsLabel')"
      class="-mx-1 flex gap-2 overflow-x-auto px-1 pb-1"
      @keydown.right.prevent="move(1)"
      @keydown.left.prevent="move(-1)"
    >
      <button
        v-for="(section, i) in sections"
        :id="`collection-tab-${section.section}`"
        :key="section.section"
        ref="tabs"
        type="button"
        role="tab"
        class="min-h-11 shrink-0 rounded-full border px-4 font-semibold whitespace-nowrap"
        :class="i === active ? 'border-erenik bg-erenik text-white' : 'border-stone-dark bg-white'"
        :aria-selected="i === active"
        :aria-controls="`collection-panel-${section.section}`"
        :tabindex="i === active ? 0 : -1"
        @click="active = i"
      >
        {{ section.title }}
      </button>
    </div>
    <div
      :id="`collection-panel-${current.section}`"
      role="tabpanel"
      :aria-labelledby="`collection-tab-${current.section}`"
      class="mt-4 grid gap-5 rounded-[var(--sn-radius-card)] border border-stone bg-white p-4 sm:p-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]"
    >
      <div>
        <p class="max-w-prose whitespace-pre-line">{{ current.body }}</p>
        <SourceNote
          :label="current.source_label"
          :pages="current.source_pages"
          :url="current.source_url"
          :other-language="current.locale !== pageLocale"
        />
      </div>
      <div v-if="objects.length" class="rounded-[var(--sn-radius-card)] bg-limestone-deep p-4">
        <p class="text-sm font-semibold text-walnut-soft" aria-live="polite">
          {{ t('heritage.objectCount', { n: item + 1, total: objects.length }) }}
        </p>
        <p class="mt-1 font-serif text-2xl font-bold">{{ objects[item]?.title }}</p>
        <p v-if="objects[item]?.detail" class="mt-1">{{ objects[item]?.detail }}</p>
        <p v-if="objects[item]?.pages" class="mt-1 text-sm text-ochre">{{ objects[item]?.pages }}</p>
        <div v-if="objects.length > 1" class="mt-4 flex gap-2">
          <button
            type="button"
            class="flex min-h-11 items-center gap-1 rounded-md border border-stone-dark bg-white px-3"
            :aria-label="t('heritage.previousObject')"
            @click="item = (item - 1 + objects.length) % objects.length"
          >
            <ChevronLeft class="size-4" aria-hidden="true" />{{ t('heritage.previous') }}
          </button>
          <button
            type="button"
            class="flex min-h-11 items-center gap-1 rounded-md border border-stone-dark bg-white px-3"
            :aria-label="t('heritage.nextObject')"
            @click="item = (item + 1) % objects.length"
          >
            {{ t('heritage.next') }}<ChevronRight class="size-4" aria-hidden="true" />
          </button>
        </div>
        <ul class="mt-4 flex flex-wrap gap-2" :aria-label="t('heritage.relatedObjects')">
          <li v-for="(object, i) in objects" :key="i">
            <button
              type="button"
              class="min-h-9 rounded-full px-3 text-sm"
              :class="i === item ? 'bg-walnut text-white' : 'bg-white ring-1 ring-stone'"
              :aria-pressed="i === item"
              @click="item = i"
            >
              {{ object.title }}
            </button>
          </li>
        </ul>
      </div>
    </div>
  </div>
</template>
