<script setup lang="ts">
/**
 * Responsive photo: the browser picks the WebP variant that fits (480 / 960 / 1600 px).
 * Width/height are set from the API to avoid layout shift; lazy by default.
 */
import { computed } from 'vue'
import type { ImageOut } from '@/types/api'

const props = withDefaults(defineProps<{ image: ImageOut; sizes?: string; eager?: boolean }>(), {
  sizes: '(min-width: 768px) 50vw, 100vw',
  eager: false,
})
const srcset = computed(
  () => `${props.image.urls.sm} 480w, ${props.image.urls.md} 960w, ${props.image.urls.lg} 1600w`,
)
</script>

<template>
  <img
    :src="image.urls.md"
    :srcset="srcset"
    :sizes="sizes"
    :alt="image.alt"
    :width="image.width ?? undefined"
    :height="image.height ?? undefined"
    :loading="eager ? 'eager' : 'lazy'"
    decoding="async"
    class="bg-limestone-deep object-cover"
  />
</template>
