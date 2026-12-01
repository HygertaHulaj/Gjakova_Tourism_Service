<script setup lang="ts">
/**
 * Fullscreen photo viewer: a modal dialog with Previous / Next, arrow keys, Escape, swipe, a counter, the alternative
 * text and the photo credit. Focus moves into the dialog and returns to the opener on close. Only photos the API
 * returns (usage rights confirmed) ever reach this component.
 */
import { ChevronLeft, ChevronRight, X } from 'lucide-vue-next'
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import type { ImageOut } from '@/types/api'

const props = defineProps<{ images: ImageOut[]; start: number; label: string }>()
const emit = defineEmits<{ close: [index: number] }>()
const { t } = useI18n()
const index = ref(props.start)
const current = computed(() => props.images[index.value]!)
const dialog = ref<HTMLElement>()
const opener = document.activeElement as HTMLElement | null
let touchX: number | null = null
function touchStart(event: TouchEvent) {
  touchX = event.touches[0]?.clientX ?? null
}
function touchEnd(event: TouchEvent) {
  const end = event.changedTouches[0]?.clientX
  if (touchX !== null && end !== undefined && Math.abs(end - touchX) > 50) go(end < touchX ? 1 : -1)
  touchX = null
}

function go(step: number) {
  index.value = (index.value + step + props.images.length) % props.images.length
}
function close() {
  emit('close', index.value)
  void nextTick(() => opener?.focus?.())
}
function key(event: KeyboardEvent) {
  if (event.key === 'Escape') close()
  else if (event.key === 'ArrowRight') go(1)
  else if (event.key === 'ArrowLeft') go(-1)
}
onMounted(() => {
  document.documentElement.style.overflow = 'hidden'
  dialog.value?.focus()
})
onBeforeUnmount(() => (document.documentElement.style.overflow = ''))
</script>

<template>
  <div
    ref="dialog"
    role="dialog"
    aria-modal="true"
    :aria-label="label"
    tabindex="-1"
    class="fixed inset-0 z-[2000] flex flex-col bg-walnut/95 text-white focus:outline-none"
    @keydown="key"
    @touchstart.passive="touchStart"
    @touchend="touchEnd"
  >
    <div class="flex items-center justify-between gap-2 px-3 pt-[max(0.75rem,env(safe-area-inset-top))]">
      <p class="text-sm" aria-live="polite">
        {{ t('gallery.counter', { n: index + 1, total: images.length }) }}
      </p>
      <button
        type="button"
        class="flex size-11 items-center justify-center rounded-full bg-white/10 hover:bg-white/20"
        :aria-label="t('gallery.close')"
        @click="close"
      >
        <X class="size-6" aria-hidden="true" />
      </button>
    </div>
    <div class="relative flex min-h-0 flex-1 items-center justify-center px-2 py-3">
      <img
        :key="current.urls.lg"
        :src="current.urls.lg"
        :srcset="`${current.urls.md} 960w, ${current.urls.lg} 1600w`"
        sizes="100vw"
        :alt="current.alt"
        class="max-h-full max-w-full object-contain"
      />
      <template v-if="images.length > 1">
        <button
          type="button"
          class="absolute left-2 flex size-12 items-center justify-center rounded-full bg-walnut/70 hover:bg-walnut"
          :aria-label="t('gallery.previous')"
          @click="go(-1)"
        >
          <ChevronLeft class="size-7" aria-hidden="true" />
        </button>
        <button
          type="button"
          class="absolute right-2 flex size-12 items-center justify-center rounded-full bg-walnut/70 hover:bg-walnut"
          :aria-label="t('gallery.next')"
          @click="go(1)"
        >
          <ChevronRight class="size-7" aria-hidden="true" />
        </button>
      </template>
    </div>
    <p class="px-4 pb-[max(1rem,env(safe-area-inset-bottom))] text-center text-sm text-limestone">
      {{ current.caption || current.alt }}
      <span v-if="current.credit" class="block text-xs opacity-80">{{
        t('place.photoCredit', { credit: current.credit })
      }}</span>
    </p>
  </div>
</template>
