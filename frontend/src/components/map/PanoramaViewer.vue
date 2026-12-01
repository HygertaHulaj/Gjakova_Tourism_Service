<script setup lang="ts">
/**
 * Viewer for an authorised 360° panorama (equirectangular, 2:1). Drag, swipe or use the arrow keys to look around.
 * Built on the project's existing Three.js; loaded only when a panorama is opened. Shows the scene's attribution,
 * licence and capture date with the image, always.
 */
import { X } from 'lucide-vue-next'
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import * as THREE from 'three'
import type { StreetScene } from '@/map/streetImagery'

const props = defineProps<{ scene: StreetScene; locale: 'sq' | 'en' }>()
const emit = defineEmits<{ close: [] }>()
const { t } = useI18n()
const host = ref<HTMLElement>()
const failed = ref(false)
const loading = ref(true)

let renderer: THREE.WebGLRenderer | undefined
let frame = 0
let lon = 0 // degrees, relative to the panorama's centre
let lat = 0
let drag: { x: number; y: number; lon: number; lat: number } | null = null
const close = ref<HTMLButtonElement>()

function onKey(event: KeyboardEvent) {
  if (event.key === 'Escape') emit('close')
  else if (event.key === 'ArrowLeft') lon -= 10
  else if (event.key === 'ArrowRight') lon += 10
  else if (event.key === 'ArrowUp') lat = Math.min(80, lat + 8)
  else if (event.key === 'ArrowDown') lat = Math.max(-80, lat - 8)
  else return
  event.preventDefault()
}

onMounted(() => {
  const el = host.value!
  try {
    renderer = new THREE.WebGLRenderer({ antialias: true })
  } catch {
    failed.value = true
    loading.value = false
    return
  }
  renderer.setPixelRatio(Math.min(2, window.devicePixelRatio))
  el.appendChild(renderer.domElement)
  const scene = new THREE.Scene()
  const camera = new THREE.PerspectiveCamera(72, 1, 0.1, 100)
  const geometry = new THREE.SphereGeometry(50, 60, 40)
  geometry.scale(-1, 1, 1) // look at the inside of the sphere
  new THREE.TextureLoader().load(
    props.scene.imageUrl,
    (texture) => {
      texture.colorSpace = THREE.SRGBColorSpace
      scene.add(new THREE.Mesh(geometry, new THREE.MeshBasicMaterial({ map: texture })))
      loading.value = false
    },
    undefined,
    () => {
      failed.value = true
      loading.value = false
    },
  )
  const resize = () => {
    const { clientWidth: w, clientHeight: h } = el
    renderer!.setSize(w, h)
    camera.aspect = w / Math.max(1, h)
    camera.updateProjectionMatrix()
  }
  resize()
  const observer = new ResizeObserver(resize)
  observer.observe(el)
  const render = () => {
    const phi = THREE.MathUtils.degToRad(90 - lat)
    const theta = THREE.MathUtils.degToRad(lon - 90)
    camera.lookAt(Math.sin(phi) * Math.cos(theta), Math.cos(phi), Math.sin(phi) * Math.sin(theta))
    renderer!.render(scene, camera)
    frame = requestAnimationFrame(render)
  }
  render()
  el.addEventListener('pointerdown', (e) => {
    drag = { x: e.clientX, y: e.clientY, lon, lat }
    el.setPointerCapture(e.pointerId)
  })
  el.addEventListener('pointermove', (e) => {
    if (!drag) return
    lon = drag.lon - (e.clientX - drag.x) * 0.15
    lat = Math.max(-80, Math.min(80, drag.lat + (e.clientY - drag.y) * 0.15))
  })
  el.addEventListener('pointerup', () => (drag = null))
  window.addEventListener('keydown', onKey)
  close.value?.focus()
  onBeforeUnmount(() => {
    observer.disconnect()
    geometry.dispose()
  })
})
onBeforeUnmount(() => {
  cancelAnimationFrame(frame)
  window.removeEventListener('keydown', onKey)
  renderer?.dispose()
})
</script>

<template>
  <div
    class="pointer-events-auto fixed inset-0 z-[1200] flex flex-col bg-charcoal text-white"
    role="dialog"
    aria-modal="true"
    :aria-label="scene.title[locale]"
    data-testid="panorama-viewer"
  >
    <div class="flex items-center justify-between gap-2 p-3">
      <div class="min-w-0">
        <p class="text-xs font-semibold tracking-wide text-ochre-light uppercase">{{ t('walk.panorama') }}</p>
        <p class="truncate font-serif text-lg font-bold">{{ scene.title[locale] }}</p>
      </div>
      <button
        ref="close"
        type="button"
        class="flex min-h-11 items-center gap-1 rounded-full bg-white px-4 font-semibold text-walnut"
        @click="emit('close')"
      >
        <X class="size-4" aria-hidden="true" />{{ t('walk.closePanorama') }}
      </button>
    </div>
    <div ref="host" class="relative flex-1 cursor-grab touch-none active:cursor-grabbing">
      <p v-if="loading" class="absolute inset-0 grid place-items-center">{{ t('walk.panoramaLoading') }}</p>
      <p v-if="failed" class="absolute inset-0 grid place-items-center p-6 text-center" role="alert">
        {{ t('walk.panoramaFailed') }}
      </p>
    </div>
    <p class="p-3 text-xs text-limestone">
      {{ t('walk.panoramaHelp') }} · © {{ scene.attribution }} · {{ scene.licence
      }}<template v-if="scene.capturedAt"> · {{ scene.capturedAt }}</template>
    </p>
  </div>
</template>
