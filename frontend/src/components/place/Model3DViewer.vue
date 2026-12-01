<script setup lang="ts">
/**
 * The interactive 3D landmark.
 *
 * - Nothing heavy loads until the visitor asks: the cover photo (or a quiet panel) and a button that says how
 *   big the download is. Then the viewer code and the model load, with a progress bar.
 * - Rotate by dragging, zoom by pinching/scrolling; keyboard: arrow keys rotate, Page Up / Page Down zoom.
 *   The model has a text alternative, and the place's history is always available as text next to it.
 * - No WebGL: the photo stays and a message explains it. Reduced motion: no automatic rotation.
 * - A placeholder model is labelled as such, prominently (it is not the real landmark).
 */
import { Box, RotateCw, TriangleAlert } from 'lucide-vue-next'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import AppButton from '@/components/ui/AppButton.vue'
import type { ImageOut, Model3DOut } from '@/types/api'
import { formatBytes, loadModelViewer, prefersReducedMotion, supportsWebGL } from './modelViewer'
import PlaceImage from './PlaceImage.vue'

const props = defineProps<{ model: Model3DOut; poster: ImageOut | null; placeName: string }>()
const { t, locale } = useI18n()

type State = 'idle' | 'loading' | 'ready' | 'unsupported' | 'error'
const state = ref<State>('idle')
const progress = ref(0)
const reducedMotion = prefersReducedMotion()
const size = computed(() => formatBytes(props.model.size_bytes, locale.value))
const label = computed(() => props.model.alt || t('model3d.defaultAlt', { name: props.placeName }))

async function start() {
  if (!supportsWebGL()) {
    state.value = 'unsupported'
    return
  }
  state.value = 'loading'
  progress.value = 0
  try {
    await loadModelViewer()
    state.value = 'ready'
  } catch {
    state.value = 'error'
  }
}

function onProgress(event: Event) {
  progress.value = Math.round(
    ((event as CustomEvent<{ totalProgress: number }>).detail?.totalProgress ?? 0) * 100,
  )
}
</script>

<template>
  <section aria-labelledby="model-title" class="space-y-3">
    <h2 id="model-title" class="text-2xl">{{ t('model3d.title') }}</h2>

    <p
      v-if="model.is_placeholder"
      role="note"
      class="flex gap-2 border-l-4 border-ochre bg-ochre-light px-4 py-3 font-medium"
    >
      <TriangleAlert class="mt-0.5 size-5 shrink-0 text-ochre" aria-hidden="true" />
      {{ t('model3d.placeholder') }}
    </p>

    <div class="relative aspect-[4/3] w-full overflow-hidden rounded-lg bg-erenik-light ring-1 ring-stone">
      <model-viewer
        v-if="state === 'ready'"
        :src="model.url"
        :alt="label"
        camera-controls
        touch-action="pan-y"
        :auto-rotate="reducedMotion ? undefined : ''"
        auto-rotate-delay="2000"
        interaction-prompt="auto"
        shadow-intensity="0.7"
        exposure="1"
        loading="eager"
        class="block size-full"
        style="--progress-bar-color: transparent"
        @progress="onProgress"
        @error="state = 'error'"
      />

      <template v-else>
        <PlaceImage
          v-if="poster"
          :image="poster"
          sizes="(min-width: 1024px) 700px, 100vw"
          class="size-full"
        />
        <div
          class="absolute inset-0 flex flex-col items-center justify-center gap-3 bg-walnut/45 p-4 text-center"
        >
          <template v-if="state === 'idle'">
            <AppButton class="!bg-limestone !text-erenik-dark hover:!bg-ochre-light" @click="start">
              <Box class="size-5" aria-hidden="true" />
              {{ t('model3d.load', { size }) }}
            </AppButton>
            <p class="max-w-sm text-sm text-limestone">{{ t('model3d.dataHint') }}</p>
          </template>
          <p v-else-if="state === 'loading'" role="status" class="font-medium text-limestone">
            {{ t('model3d.loading') }}
          </p>
          <div v-else class="max-w-sm rounded-md bg-limestone p-4 text-walnut" role="alert">
            <p>{{ state === 'unsupported' ? t('model3d.unsupported') : t('model3d.error') }}</p>
            <AppButton v-if="state === 'error'" class="mt-3" variant="secondary" @click="start">
              <RotateCw class="size-4" aria-hidden="true" />
              {{ t('common.retry') }}
            </AppButton>
          </div>
        </div>
      </template>

      <div
        v-if="state === 'ready' && progress < 100"
        class="absolute inset-x-0 top-0 h-1 bg-erenik-light"
        role="progressbar"
        :aria-label="t('model3d.loading')"
        aria-valuemin="0"
        aria-valuemax="100"
        :aria-valuenow="progress"
      >
        <div class="h-full bg-ochre transition-[width]" :style="{ width: `${progress}%` }" />
      </div>
    </div>

    <p v-if="state === 'ready'" class="text-sm text-walnut-soft">{{ t('model3d.instructions') }}</p>
    <p v-if="model.caption || model.credit" class="text-sm text-walnut-soft">
      {{ model.caption }}
      <span v-if="model.credit" class="block">{{ t('model3d.credit', { credit: model.credit }) }}</span>
    </p>
  </section>
</template>
