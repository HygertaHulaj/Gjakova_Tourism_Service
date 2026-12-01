<script setup lang="ts">
/**
 * Street-level virtual walk over the 3D city map. The camera sits at eye height (1.7 m) and moves in geographic
 * coordinates, only where movement is grounded in mapped data:
 * - "Free": along the mapped pedestrian network (OpenStreetMap walkable ways); the visitor picks a street at each
 *   junction by turning towards it. Walking through buildings, the river or private ground is impossible because
 *   nothing outside the network can be entered.
 * - "Guided": along the open tour's routed walking legs, with play / pause.
 * There is no elevation model, so the ground is flat; the panel says so. Reduced motion: no automatic walking and
 * no smoothed turns.
 */
import {
  ArrowDown,
  ArrowUp,
  Expand,
  Footprints,
  Pause,
  Play,
  RotateCcw,
  RotateCw,
  Route as RouteIcon,
  Shrink,
  X,
} from 'lucide-vue-next'
import { computed, defineAsyncComponent, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useLocaleRoute } from '@/composables/useLocaleRoute'
import {
  approachBearing,
  EYE_HEIGHT_M,
  GuidedPath,
  SPEEDS,
  type NetworkData,
  type NetworkPosition,
  type Speed,
  WalkNetwork,
} from '@/map/walkEngine'
import { nearestScene, type StreetScene } from '@/map/streetImagery'
import { metresBetween, type LatLngPair } from '@/services/routesApi'
import type { MapMarker } from '@/types/api'

export interface WalkCamera {
  startWalk: () => boolean
  walkCamera: (position: [number, number], heading: number, eyeHeight: number) => void
  stopWalk: () => void
  center: () => [number, number] | null
}

const props = defineProps<{
  camera: WalkCamera
  network: NetworkData
  places: MapMarker[]
  /** Routed walking legs of the open tour (empty when no tour is open). */
  guided: LatLngPair[][]
  guidedTitle?: string
  fullscreen: boolean
  /** Initial heading (the map's current bearing). */
  heading: number
}>()
const emit = defineEmits<{ exit: []; fullscreen: [] }>()
const { t } = useI18n()
const { to, locale } = useLocaleRoute()
const PanoramaViewer = defineAsyncComponent(() => import('./PanoramaViewer.vue'))
// Authorised 360° panoramas near the visitor (none have been supplied yet; see map/streetImagery.ts).
const panorama = shallowRef<StreetScene | null>(null)
const panoramaOpen = ref(false)
let panoramaTimer = 0

const NEARBY_M = 35
const TURN_RATE = 70 // degrees per second while a turn control is held
const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false

const net = new WalkNetwork(props.network)
const path = computed(() => {
  const legs = props.guided.filter((leg) => leg.length > 1)
  return legs.length ? new GuidedPath(legs.flat()) : null
})
const mode = ref<'free' | 'guided'>(path.value ? 'guided' : 'free')
const speed = ref<Speed>('normal')
const playing = ref(false)
const heading = ref(props.heading)
const lookOffset = ref(0)
const pos = shallowRef<NetworkPosition>(
  net.start(props.camera.center() ?? props.network.nodes[0]!, props.heading),
)
const distance = ref(0) // guided: metres from the start of the route
const blocked = ref(false)
const here = shallowRef<LatLngPair>(net.point(pos.value))
const held = { forward: false, back: false, left: false, right: false }
// A short "how to walk" card the first time (remembered on this device only; harmless if storage is blocked).
const HINT_KEY = 'stacknova.walk.hint.v1'
const showHint = ref(true)
try {
  showHint.value = localStorage.getItem(HINT_KEY) !== 'seen'
} catch {
  showHint.value = true
}
function closeHint() {
  showHint.value = false
  try {
    localStorage.setItem(HINT_KEY, 'seen')
  } catch {
    // Storage unavailable (private mode): the hint simply shows again next time.
  }
}
const atEnd = computed(() => !!path.value && distance.value >= path.value.length - 0.5)
const playLabel = computed(() =>
  playing.value
    ? t('walk.pause')
    : atEnd.value
      ? t('walk.again')
      : distance.value > 0
        ? t('walk.resume')
        : t('walk.play'),
)

function placeAt(): LatLngPair {
  return mode.value === 'guided' && path.value ? path.value.at(distance.value) : net.point(pos.value)
}
function render() {
  here.value = placeAt()
  props.camera.walkCamera(here.value, (heading.value + lookOffset.value + 360) % 360, EYE_HEIGHT_M)
}

// --- the walking loop ------------------------------------------------------------------------------------------
let frame = 0
let last = 0
function tick(now: number) {
  const dt = Math.min(0.1, last ? (now - last) / 1000 : 0)
  last = now
  const metres = SPEEDS[speed.value] * dt
  const turning = held.left !== held.right ? (held.left ? -1 : 1) : 0
  let moved = false
  if (mode.value === 'guided' && path.value) {
    const p = path.value
    if (turning) lookOffset.value = Math.max(-120, Math.min(120, lookOffset.value + turning * TURN_RATE * dt))
    const step = (held.forward || playing.value ? metres : 0) - (held.back ? metres : 0)
    if (step) {
      distance.value = Math.max(0, Math.min(p.length, distance.value + step))
      // Looking around eases back to the direction of travel once the visitor moves on.
      if (!turning)
        lookOffset.value = Math.sign(lookOffset.value) * Math.max(0, Math.abs(lookOffset.value) - 90 * dt)
      moved = true
      if (distance.value >= p.length) playing.value = false
    }
    const target = p.bearingAt(distance.value)
    const next = reduced ? target : approachBearing(heading.value, target, 120 * Math.max(dt, 0.016))
    if (next !== heading.value) [heading.value, moved] = [next, true]
  } else {
    if (turning) {
      heading.value = (heading.value + turning * TURN_RATE * dt + 360) % 360
      moved = true
    }
    if (held.forward !== held.back && metres > 0) {
      const direction = held.forward ? heading.value : (heading.value + 180) % 360
      const result = net.advance(pos.value, metres, direction)
      blocked.value = result.blocked
      if (result.position.along !== pos.value.along || result.position.a !== pos.value.a) moved = true
      pos.value = result.position
      // Follow the street's bends unless the visitor is turning on purpose.
      if (!turning && !result.blocked) {
        const travel = held.forward ? result.travelBearing : (result.travelBearing + 180) % 360
        heading.value = reduced ? travel : approachBearing(heading.value, travel, 90 * dt)
      }
    }
  }
  if (moved) render()
  frame = requestAnimationFrame(tick)
}

// --- controls --------------------------------------------------------------------------------------------------
function turnStep(direction: -1 | 1) {
  // A single press (keyboard repeat or click) turns by a fixed step; holding turns continuously in the loop.
  if (mode.value === 'guided')
    lookOffset.value = Math.max(-120, Math.min(120, lookOffset.value + direction * 30))
  else heading.value = (heading.value + direction * 30 + 360) % 360
  blocked.value = false
  render()
}
function hold(control: keyof typeof held, on: boolean) {
  held[control] = on
  if (on) showHint.value = false // the visitor has found the controls
  if (on && (control === 'forward' || control === 'back')) blocked.value = false
}
function setMode(next: 'free' | 'guided') {
  if (next === mode.value) return
  if (next === 'guided' && !path.value) return
  playing.value = false
  lookOffset.value = 0
  if (next === 'free') pos.value = net.start(here.value, heading.value)
  else distance.value = 0
  mode.value = next
  render()
}
function togglePlay() {
  if (mode.value !== 'guided' || reduced) return
  showHint.value = false
  if (path.value && distance.value >= path.value.length) distance.value = 0
  playing.value = !playing.value
}
const keys: Record<string, keyof typeof held> = {
  ArrowUp: 'forward',
  w: 'forward',
  W: 'forward',
  ArrowDown: 'back',
  s: 'back',
  S: 'back',
  ArrowLeft: 'left',
  a: 'left',
  A: 'left',
  ArrowRight: 'right',
  d: 'right',
  D: 'right',
}
function onKey(event: KeyboardEvent, down: boolean) {
  const target = event.target instanceof Element ? event.target : null
  if (target?.closest('input, select, textarea, a')) return
  const control = keys[event.key]
  if (control) {
    event.preventDefault()
    hold(control, down)
    return
  }
  if (!down) return
  if (event.key === ' ' || event.key === 'p' || event.key === 'P') {
    if (target?.closest('button')) return // the focused button handles its own activation
    event.preventDefault()
    togglePlay()
  } else if (event.key === 'Escape' && !document.fullscreenElement && !panoramaOpen.value) emit('exit')
}
const keydown = (e: KeyboardEvent) => onKey(e, true)
const keyup = (e: KeyboardEvent) => onKey(e, false)
const release = () => Object.keys(held).forEach((k) => (held[k as keyof typeof held] = false))

onMounted(() => {
  if (!props.camera.startWalk()) {
    emit('exit')
    return
  }
  if (mode.value === 'free') heading.value = net.edgeBearing(pos.value)
  else if (path.value) heading.value = path.value.bearingAt(0)
  render()
  window.addEventListener('keydown', keydown)
  window.addEventListener('keyup', keyup)
  window.addEventListener('blur', release)
  frame = requestAnimationFrame(tick)
})
onBeforeUnmount(() => {
  cancelAnimationFrame(frame)
  window.removeEventListener('keydown', keydown)
  window.removeEventListener('keyup', keyup)
  window.removeEventListener('blur', release)
  props.camera.stopWalk()
})
watch(path, (p) => {
  if (!p && mode.value === 'guided') setMode('free')
})

// --- what the visitor sees around them ------------------------------------------------------------------------
const street = computed(() => {
  if (mode.value === 'guided') return null
  void here.value
  return net.way(pos.value)
})
const nearby = computed(() => {
  let best: MapMarker | null = null
  let bestD = NEARBY_M
  for (const place of props.places) {
    const d = metresBetween(here.value, [place.latitude, place.longitude])
    if (d < bestD) [best, bestD] = [place, d]
  }
  return best ? { place: best as MapMarker, distance: Math.round(bestD) } : null
})
const status = computed(() => {
  if (mode.value === 'guided' && path.value) {
    if (distance.value >= path.value.length) return t('walk.routeEnd')
    return t('walk.guidedProgress', {
      done: Math.round(distance.value),
      total: Math.round(path.value.length),
    })
  }
  if (blocked.value) return t('walk.blocked')
  const way = street.value
  if (!way) return t('walk.onNetwork')
  return way.name
    ? way.steps
      ? t('walk.onSteps', { name: way.name })
      : way.name
    : t(`walk.highway.${way.highway}`, t('walk.unnamed'))
})

// Mini-map: north-up, 150 m around the visitor, with the heading arrow. Refreshed a few times a second.
const RADIUS = 150
const SIZE = 132
const mini = shallowRef<{ lines: string[]; route: string | null }>({ lines: [], route: null })
let miniTimer = 0
function project(p: LatLngPair, c: LatLngPair): [number, number] {
  const k = SIZE / 2 / RADIUS
  const x = (p[1] - c[1]) * 111_320 * Math.cos((c[0] * Math.PI) / 180) * k + SIZE / 2
  const y = -(p[0] - c[0]) * 111_320 * k + SIZE / 2
  return [Math.round(x * 10) / 10, Math.round(y * 10) / 10]
}
function drawMini() {
  const c = here.value
  const lines: string[] = []
  for (const [a, b] of props.network.edges) {
    const pa = props.network.nodes[a]!
    if (metresBetween(pa, c) > RADIUS * 1.6) continue
    const [x1, y1] = project(pa, c)
    const [x2, y2] = project(props.network.nodes[b]!, c)
    lines.push(`M${x1} ${y1}L${x2} ${y2}`)
  }
  const route =
    mode.value === 'guided' && path.value
      ? path.value.points.map((p, i) => `${i ? 'L' : 'M'}${project(p, c).join(' ')}`).join('')
      : null
  mini.value = { lines, route }
}
onMounted(() => {
  drawMini()
  miniTimer = window.setInterval(drawMini, 300)
  const lookUp = async () => (panorama.value = await nearestScene(here.value))
  void lookUp()
  panoramaTimer = window.setInterval(lookUp, 1000)
})
onBeforeUnmount(() => {
  window.clearInterval(miniTimer)
  window.clearInterval(panoramaTimer)
})
const arrow = computed(() => (heading.value + lookOffset.value + 360) % 360)

function placeLink(place: MapMarker) {
  return place.has_heritage ? to('heritage', { slug: place.slug }) : to('place', { slug: place.slug })
}
const pad =
  'flex size-12 touch-none items-center justify-center rounded-full bg-white/95 text-walnut shadow-lg ring-1 ring-stone select-none active:bg-limestone-deep sm:size-14'
</script>

<template>
  <section
    class="sn-walk pointer-events-none absolute inset-0 z-[1100] flex flex-col justify-between p-2 sm:p-3"
    :aria-label="t('walk.title')"
    data-testid="street-walk"
  >
    <!-- Top: title with exit and fullscreen, mode, speed. -->
    <div class="pointer-events-auto flex">
      <div
        class="w-full rounded-2xl bg-walnut/92 px-3 py-2.5 text-white shadow-lg sm:max-w-[34rem] sm:px-4 sm:py-3"
      >
        <div class="flex items-center justify-between gap-2">
          <p class="flex min-w-0 items-center gap-2 font-semibold">
            <Footprints class="size-4 shrink-0" aria-hidden="true" /><span class="truncate">{{
              t('walk.title')
            }}</span>
          </p>
          <div class="flex shrink-0 gap-1.5">
            <button
              type="button"
              class="flex size-10 items-center justify-center rounded-full bg-white/15 hover:bg-white/25"
              :aria-pressed="fullscreen"
              :title="t('mapUi.fullscreen')"
              @click="emit('fullscreen')"
            >
              <component :is="fullscreen ? Shrink : Expand" class="size-5" aria-hidden="true" />
              <span class="sr-only">{{ t('mapUi.fullscreen') }}</span>
            </button>
            <button
              type="button"
              class="flex min-h-10 items-center gap-1 rounded-full bg-white px-3 text-sm font-semibold text-walnut"
              @click="emit('exit')"
            >
              <X class="size-4" aria-hidden="true" />{{ t('walk.exit') }}
            </button>
          </div>
        </div>
        <div class="mt-2 flex flex-wrap gap-1" role="radiogroup" :aria-label="t('walk.mode')">
          <button
            type="button"
            role="radio"
            :aria-checked="mode === 'free'"
            class="min-h-9 rounded-full px-3 text-sm font-semibold"
            :class="mode === 'free' ? 'bg-white text-walnut' : 'bg-white/15'"
            @click="setMode('free')"
          >
            {{ t('walk.free') }}
          </button>
          <button
            type="button"
            role="radio"
            :aria-checked="mode === 'guided'"
            :disabled="!path"
            :title="path ? undefined : t('walk.guidedNeedsTour')"
            class="min-h-9 rounded-full px-3 text-sm font-semibold disabled:opacity-50"
            :class="mode === 'guided' ? 'bg-white text-walnut' : 'bg-white/15'"
            @click="setMode('guided')"
          >
            <RouteIcon class="mr-1 inline size-4" aria-hidden="true" />{{ t('walk.guided') }}
          </button>
          <label class="flex min-h-9 items-center gap-1 rounded-full bg-white/15 px-3 text-sm">
            <span class="sr-only sm:not-sr-only">{{ t('walk.speed') }}</span>
            <select
              v-model="speed"
              class="bg-transparent font-semibold text-white [&>option]:text-walnut"
              :aria-label="t('walk.speed')"
              data-testid="walk-speed"
            >
              <option value="slow">{{ t('walk.speeds.slow') }}</option>
              <option value="normal">{{ t('walk.speeds.normal') }}</option>
              <option value="fast">{{ t('walk.speeds.fast') }}</option>
            </select>
          </label>
        </div>
        <p class="mt-2 text-xs text-limestone">
          <span class="max-sm:hidden">{{
            mode === 'guided' ? t('walk.guidedNote', { tour: guidedTitle ?? '' }) : t('walk.freeNote')
          }}</span>
          {{ t('walk.flat') }}
        </p>
      </div>
    </div>

    <button
      v-if="panorama"
      type="button"
      class="pointer-events-auto flex min-h-11 w-fit items-center gap-2 self-start rounded-full bg-forest px-4 font-semibold text-white shadow-lg"
      data-testid="walk-panorama"
      @click="panoramaOpen = true"
    >
      360° · {{ panorama.title[locale] }}
    </button>
    <PanoramaViewer
      v-if="panoramaOpen && panorama"
      :scene="panorama"
      :locale="locale"
      @close="panoramaOpen = false"
    />

    <!-- Middle-left: nearby landmark. -->
    <div v-if="nearby" class="pointer-events-auto self-start" data-testid="walk-nearby">
      <div class="max-w-60 rounded-2xl bg-white/95 px-3 py-2 shadow-lg ring-1 ring-stone sm:max-w-72 sm:py-3">
        <p class="text-xs font-semibold tracking-wide text-erenik uppercase">
          {{ t('walk.nearby', { n: nearby.distance }) }}
          <span v-if="nearby.place.category?.name" class="font-normal text-walnut-soft normal-case">
            · {{ nearby.place.category.name }}</span
          >
        </p>
        <p class="font-serif text-lg leading-tight font-bold">{{ nearby.place.name }}</p>
        <p
          v-if="nearby.place.short_description"
          class="mt-0.5 line-clamp-2 text-sm text-walnut-soft max-sm:hidden"
        >
          {{ nearby.place.short_description }}
        </p>
        <RouterLink
          :to="placeLink(nearby.place)"
          class="mt-1 inline-flex min-h-11 items-center font-semibold text-erenik hover:underline"
          >{{ nearby.place.has_heritage ? t('tours.history') : t('walk.openPlace') }}</RouterLink
        >
      </div>
    </div>

    <div
      v-if="showHint"
      class="pointer-events-auto absolute inset-x-3 top-1/2 z-10 mx-auto max-w-sm -translate-y-1/2 rounded-2xl bg-white/97 p-4 shadow-xl ring-1 ring-stone"
      role="note"
      data-testid="walk-hint"
    >
      <p class="font-serif text-lg font-bold">{{ t('walk.hintTitle') }}</p>
      <ul class="mt-1 list-disc space-y-0.5 pl-5 text-sm">
        <li>{{ mode === 'guided' ? t('walk.hintGuided') : t('walk.hintFree') }}</li>
        <li>{{ t('walk.hintTurn') }}</li>
        <li class="max-sm:hidden">{{ t('walk.hintKeys') }}</li>
        <li>{{ t('walk.hintExit') }}</li>
      </ul>
      <button
        type="button"
        class="mt-3 min-h-11 w-full rounded-full bg-walnut font-semibold text-white"
        @click="closeHint"
      >
        {{ t('walk.gotIt') }}
      </button>
    </div>

    <!-- Bottom: status, controls, mini-map. -->
    <div class="flex items-end justify-between gap-2">
      <div class="pointer-events-auto flex flex-col gap-2">
        <p
          class="max-w-[min(26rem,calc(100vw-11rem))] rounded-full bg-walnut/92 px-4 py-2 text-sm text-white shadow"
          aria-live="polite"
          data-testid="walk-status"
        >
          {{ status }}
        </p>
        <button
          v-if="mode === 'guided' && !reduced"
          type="button"
          class="flex min-h-11 w-fit items-center gap-2 rounded-full bg-erenik px-4 font-semibold text-white shadow-lg"
          :aria-pressed="playing"
          data-testid="walk-play"
          @click="togglePlay"
        >
          <component :is="playing ? Pause : atEnd ? RotateCcw : Play" class="size-5" aria-hidden="true" />{{
            playLabel
          }}
        </button>
        <div class="flex items-center gap-2">
          <button
            type="button"
            :class="pad"
            :aria-label="t('walk.turnLeft')"
            :title="t('walk.turnLeft')"
            @pointerdown="hold('left', true)"
            @pointerup="hold('left', false)"
            @pointerleave="hold('left', false)"
            @pointercancel="hold('left', false)"
            @keydown.enter.prevent="turnStep(-1)"
            @keydown.space.prevent="turnStep(-1)"
            @contextmenu.prevent
          >
            <RotateCcw class="size-6" aria-hidden="true" />
          </button>
          <div class="flex flex-col gap-2">
            <button
              type="button"
              :class="pad"
              :aria-label="t('walk.forward')"
              :title="t('walk.forward')"
              data-testid="walk-forward"
              @pointerdown="hold('forward', true)"
              @pointerup="hold('forward', false)"
              @pointerleave="hold('forward', false)"
              @pointercancel="hold('forward', false)"
              @contextmenu.prevent
            >
              <ArrowUp class="size-6" aria-hidden="true" />
            </button>
            <button
              type="button"
              :class="pad"
              :aria-label="t('walk.back')"
              :title="t('walk.back')"
              @pointerdown="hold('back', true)"
              @pointerup="hold('back', false)"
              @pointerleave="hold('back', false)"
              @pointercancel="hold('back', false)"
              @contextmenu.prevent
            >
              <ArrowDown class="size-6" aria-hidden="true" />
            </button>
          </div>
          <button
            type="button"
            :class="pad"
            :aria-label="t('walk.turnRight')"
            :title="t('walk.turnRight')"
            @pointerdown="hold('right', true)"
            @pointerup="hold('right', false)"
            @pointerleave="hold('right', false)"
            @pointercancel="hold('right', false)"
            @keydown.enter.prevent="turnStep(1)"
            @keydown.space.prevent="turnStep(1)"
            @contextmenu.prevent
          >
            <RotateCw class="size-6" aria-hidden="true" />
          </button>
        </div>
        <p class="sr-only">{{ t('walk.keys') }}</p>
      </div>
      <figure class="pointer-events-auto shrink-0 rounded-2xl bg-white/95 p-1.5 shadow-lg ring-1 ring-stone">
        <svg
          :width="SIZE"
          :height="SIZE"
          :viewBox="`0 0 ${SIZE} ${SIZE}`"
          role="img"
          :aria-label="t('walk.miniMap')"
          data-testid="walk-minimap"
          class="block max-sm:size-24"
        >
          <rect :width="SIZE" :height="SIZE" rx="10" fill="#f3ece1" />
          <path
            :d="mini.lines.join('')"
            stroke="#c9b79f"
            stroke-width="2"
            fill="none"
            stroke-linecap="round"
          />
          <path
            v-if="mini.route"
            :d="mini.route"
            stroke="#82252b"
            stroke-width="3"
            fill="none"
            stroke-linejoin="round"
          />
          <g :transform="`translate(${SIZE / 2} ${SIZE / 2}) rotate(${arrow})`">
            <path d="M0 -10 L6 7 L0 3 L-6 7 Z" fill="#2f2420" stroke="#fff" stroke-width="1.5" />
          </g>
          <text x="6" y="14" font-size="10" font-weight="700" fill="#2f2420">N</text>
        </svg>
        <figcaption class="px-1 text-[10px] text-walnut-soft">© OpenStreetMap</figcaption>
      </figure>
    </div>
  </section>
</template>
