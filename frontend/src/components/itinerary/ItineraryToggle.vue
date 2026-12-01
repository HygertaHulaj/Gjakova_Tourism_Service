<script setup lang="ts">
/** "Add to itinerary" for a place or event. Saved stops stay in this browser until the visitor plans. */
import { BookmarkCheck, BookmarkPlus } from 'lucide-vue-next'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { useNotifications } from '@/composables/useNotifications'
import { useItinerary, type SavedStop } from '@/composables/useItinerary'

const props = withDefaults(defineProps<{ stop: SavedStop; block?: boolean }>(), { block: false })
const { t } = useI18n()
const { notify } = useNotifications()
const itinerary = useItinerary()
const saved = computed(() => itinerary.has(props.stop.kind, props.stop.slug))

function toggle() {
  const wasSaved = saved.value
  if (!itinerary.toggle(props.stop)) {
    notify('error', t('itinerary.full'))
    return
  }
  notify('success', t(wasSaved ? 'itinerary.removed' : 'itinerary.added', { name: props.stop.name }))
}
</script>

<template>
  <button
    type="button"
    class="inline-flex min-h-11 items-center justify-center gap-2 rounded-[var(--sn-radius-control)] border px-4 font-bold"
    :class="[
      block ? 'w-full' : '',
      saved
        ? 'border-success bg-success-light text-success'
        : 'border-stone-dark bg-white text-erenik-dark hover:bg-erenik-light',
    ]"
    :aria-pressed="saved"
    @click="toggle"
  >
    <component :is="saved ? BookmarkCheck : BookmarkPlus" class="size-4" aria-hidden="true" />
    {{ saved ? t('itinerary.saved') : t('itinerary.add') }}
  </button>
</template>
