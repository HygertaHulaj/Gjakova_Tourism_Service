<script setup lang="ts">
/**
 * The map's single contextual panel. Desktop and tablet (≥ 768 px): a side panel over the left of the map.
 * Phones: a bottom sheet with two heights (peek and expanded) that the visitor drags by its handle; the handle is
 * also a button, so keyboard and screen-reader users can expand or collapse it. Dragging well below the peek height
 * closes the sheet. Escape closes it everywhere.
 */
import { X } from 'lucide-vue-next'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'

const props = withDefaults(defineProps<{ labelledby: string; accent?: 'brand' | 'ochre' | 'walnut' }>(), {
  accent: 'brand',
})
const emit = defineEmits<{ close: [] }>()
const { t } = useI18n()

const phone = ref(false)
let query: MediaQueryList | undefined
const sync = () => (phone.value = !!query?.matches)
onMounted(() => {
  query = window.matchMedia?.('(max-width: 767px)')
  sync()
  query?.addEventListener?.('change', sync)
})
onBeforeUnmount(() => query?.removeEventListener?.('change', sync))

const expanded = ref(false)
const drag = ref<number | null>(null) // current drag offset in px while dragging
let startY = 0
let moved = false
let activePointer: number | null = null
let blockPointerClick = false
const PEEK = 0.46 // share of the map height when collapsed
const FULL = 0.9

const style = computed(() => {
  if (!phone.value) return undefined
  const base = expanded.value ? FULL : PEEK
  const offset = drag.value ?? 0
  return {
    height: `calc(${base * 100}% - ${Math.round(offset)}px)`,
    transition: drag.value === null ? 'height 0.22s ease' : 'none',
  }
})

function down(event: PointerEvent) {
  if (!phone.value || !event.isPrimary || event.button !== 0) return
  activePointer = event.pointerId
  blockPointerClick = false
  startY = event.clientY
  moved = false
  drag.value = 0
  ;(event.currentTarget as HTMLElement).setPointerCapture?.(event.pointerId)
}
function move(event: PointerEvent) {
  if (event.pointerId !== activePointer || drag.value === null) return
  drag.value = event.clientY - startY
  if (Math.abs(drag.value) > 6) moved = true
}
function up(event: PointerEvent) {
  if (event.pointerId !== activePointer || drag.value === null) return
  const offset = drag.value
  activePointer = null
  drag.value = null
  if (!moved) return
  blockPointerClick = true
  if (offset < -40) expanded.value = true
  else if (offset > 40 && expanded.value) expanded.value = false
  else if (offset > 90) emit('close')
}
function cancel() {
  activePointer = null
  drag.value = null
}

function toggle(event: MouseEvent) {
  if (event.detail > 0 && blockPointerClick) {
    blockPointerClick = false
    return
  }
  expanded.value = !expanded.value
}
const panel = ref<HTMLElement>()
watch(
  () => props.labelledby,
  () => {
    expanded.value = false
    panel.value?.scrollTo?.({ top: 0 })
  },
)
defineExpose({ expanded })
</script>

<template>
  <section
    ref="panel"
    :aria-labelledby="labelledby"
    class="map-sheet absolute z-[1100] flex flex-col overflow-hidden bg-white shadow-[var(--sn-shadow-float)] ring-1 ring-stone max-md:inset-x-0 max-md:bottom-0 max-md:rounded-t-[1.35rem] md:top-3 md:bottom-3 md:left-3 md:w-[23.5rem] md:rounded-[var(--sn-radius-card)]"
    :style="style"
  >
    <div
      class="h-1.5 shrink-0"
      :class="{ brand: 'bg-erenik', ochre: 'bg-ochre', walnut: 'bg-walnut' }[accent]"
      aria-hidden="true"
    />
    <div class="flex shrink-0 items-center justify-between gap-2 px-2 pt-1">
      <button
        type="button"
        class="flex min-h-11 flex-1 touch-none items-center justify-center md:pointer-events-none md:invisible"
        :aria-expanded="expanded"
        :aria-label="expanded ? t('mapUi.collapse') : t('mapUi.expand')"
        @pointerdown="down"
        @pointermove="move"
        @pointerup="up"
        @pointercancel="cancel"
        @lostpointercapture="cancel"
        @click="toggle"
      >
        <span class="h-1.5 w-11 rounded-full bg-stone-dark/60" aria-hidden="true" />
      </button>
      <button
        type="button"
        class="flex size-11 shrink-0 items-center justify-center rounded-full hover:bg-limestone-deep"
        :aria-label="t('map.close')"
        @click="emit('close')"
      >
        <X class="size-5" aria-hidden="true" />
      </button>
    </div>
    <div
      class="min-h-0 flex-1 overflow-y-auto overscroll-contain px-4 pb-[calc(1rem+env(safe-area-inset-bottom))]"
    >
      <slot />
    </div>
  </section>
</template>

<style scoped>
@media (prefers-reduced-motion: reduce) {
  .map-sheet {
    transition: none !important;
  }
}
</style>
