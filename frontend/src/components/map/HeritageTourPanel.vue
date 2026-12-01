<script setup lang="ts">
/**
 * Guided tour content for the map's single panel. The page opens it only when the tour has published stops, so an
 * empty tour never covers the map. Shows progress, the current stop and a numbered strip of stops; selecting a stop
 * highlights it on the map (the page owns the selection). Where the page passes routed walking legs (mapped
 * streets), distances come from them; otherwise the straight-line distance is labelled as such.
 */
import { ArrowRight, BookmarkPlus, ChevronLeft, ChevronRight, Footprints } from 'lucide-vue-next'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import ItineraryToggle from '@/components/itinerary/ItineraryToggle.vue'
import AppButton from '@/components/ui/AppButton.vue'
import { useItinerary } from '@/composables/useItinerary'
import { useLocaleRoute } from '@/composables/useLocaleRoute'
import { useNotifications } from '@/composables/useNotifications'
import { distanceMeters } from '@/map/geo'
import { tourStops, type HeritageTour } from '@/map/heritageTours'
import type { MapMarker } from '@/types/api'
import { distanceParts } from '@/utils/format'

const props = defineProps<{
  tour: HeritageTour
  places: MapMarker[]
  selected: string | null
  /** Routed walking legs keyed by the official position of the stop they lead to. */
  legs?: Map<number, { distance_m: number; duration_min: number }>
  /** Street-level walking is available (3D view). */
  canWalk?: boolean
}>()
const emit = defineEmits<{ select: [slug: string]; walk: [] }>()
const { t } = useI18n()
const { to } = useLocaleRoute()
const { notify } = useNotifications()
const itinerary = useItinerary()

const stops = computed(() => tourStops(props.tour, props.places))
const index = computed(() => stops.value.findIndex((s) => s.slug === props.selected))
const current = computed(() => stops.value[index.value] ?? null)
// Official tours number stops as published (some official stops have no place on the map yet).
const official = (slug: string, i: number) => props.tour.positions?.[slug] ?? i + 1
const total = computed(() => props.tour.totalStops ?? stops.value.length)
const currentNumber = computed(() => (current.value ? official(current.value.slug, index.value) : 0))

function step(delta: number) {
  if (!stops.value.length) return
  const next = index.value < 0 ? 0 : Math.min(stops.value.length - 1, Math.max(0, index.value + delta))
  emit('select', stops.value[next]!.slug)
}
function legTo(i: number): string | null {
  const previous = stops.value[i - 1]
  if (!previous) return null
  const routed = props.legs?.get(official(stops.value[i]!.slug, i))
  if (routed) {
    const walk = distanceParts(routed.distance_m)
    return t('tour.walkFromPrevious', {
      distance: t(walk.key, { n: walk.n }),
      n: Math.max(1, Math.round(routed.duration_min)),
    })
  }
  const parts = distanceParts(distanceMeters(previous, stops.value[i]!))
  return t('tour.fromPrevious', { distance: t(parts.key, { n: parts.n }) })
}
function saveAll() {
  const added = stops.value.filter((s) => itinerary.add({ kind: 'place', slug: s.slug, name: s.name })).length
  notify(
    added === stops.value.length ? 'success' : 'error',
    added === stops.value.length ? t('tour.allSaved') : t('itinerary.full'),
  )
}
</script>

<template>
  <div>
    <p class="text-sm font-semibold tracking-wide text-ochre uppercase">{{ t('mapUi.guidedTour') }}</p>
    <h2 id="tour-title" class="text-2xl leading-tight">{{ tour.title ?? t(tour.titleKey) }}</h2>

    <div class="mt-3">
      <p class="flex justify-between text-sm font-semibold" aria-live="polite">
        <span>{{
          current
            ? t('mapUi.stopOf', { n: currentNumber, total })
            : total > stops.length
              ? t('mapUi.stopsOnMap', { n: total, shown: stops.length })
              : t('mapUi.stopsCount', { n: stops.length }, stops.length)
        }}</span>
      </p>
      <div
        class="mt-1 h-1.5 overflow-hidden rounded-full bg-limestone-deep"
        role="progressbar"
        :aria-valuemin="0"
        :aria-valuemax="total"
        :aria-valuenow="currentNumber"
        :aria-label="t('mapUi.tourProgress')"
      >
        <div
          class="h-full rounded-full bg-erenik transition-[width]"
          :style="{ width: `${(currentNumber / total) * 100}%` }"
        />
      </div>
    </div>

    <div v-if="current" class="mt-4 rounded-[var(--sn-radius-card)] bg-limestone p-3">
      <p class="text-sm text-walnut-soft">{{ current.category.name }}</p>
      <h3 class="font-serif text-xl font-bold">{{ current.name }}</h3>
      <p v-if="legTo(index)" class="text-xs text-walnut-soft">{{ legTo(index) }}</p>
      <p class="mt-1">{{ current.short_description }}</p>
      <div class="mt-3 grid grid-cols-2 gap-2">
        <AppButton
          :to="
            current.has_heritage
              ? to('heritage', { slug: current.slug })
              : to('place', { slug: current.slug })
          "
          class="col-span-2"
        >
          {{ current.has_heritage ? t('map.exploreHeritage') : t('map.details') }}
          <ArrowRight class="size-4" aria-hidden="true" />
        </AppButton>
        <ItineraryToggle
          class="col-span-2"
          :stop="{ kind: 'place', slug: current.slug, name: current.name }"
        />
      </div>
    </div>
    <p v-else class="mt-3 text-walnut-soft">{{ tour.lead ?? t(tour.leadKey) }}</p>

    <div class="mt-3 flex gap-2">
      <button
        type="button"
        class="flex min-h-11 flex-1 items-center justify-center gap-1 rounded-[var(--sn-radius-control)] border border-stone-dark font-semibold disabled:opacity-50"
        :disabled="index <= 0"
        @click="step(-1)"
      >
        <ChevronLeft class="size-4" aria-hidden="true" />{{ t('tour.previous') }}
      </button>
      <button
        type="button"
        class="flex min-h-11 flex-1 items-center justify-center gap-1 rounded-[var(--sn-radius-control)] bg-walnut font-semibold text-white disabled:opacity-50"
        :disabled="index >= stops.length - 1"
        @click="step(1)"
      >
        {{ index < 0 ? t('tour.start') : t('tour.next') }}<ChevronRight class="size-4" aria-hidden="true" />
      </button>
    </div>

    <AppButton
      v-if="canWalk"
      class="mt-2"
      block
      variant="secondary"
      data-testid="tour-walk"
      @click="emit('walk')"
    >
      <Footprints class="size-4" aria-hidden="true" />{{ t('tour.walkRoute') }}
    </AppButton>

    <ol class="mt-4 space-y-1" :aria-label="t('mapUi.tourStops')">
      <li v-for="(stop, i) in stops" :key="stop.slug">
        <button
          type="button"
          class="flex min-h-11 w-full items-center gap-3 rounded-md px-2 py-1 text-left"
          :class="stop.slug === selected ? 'bg-erenik-light' : 'hover:bg-limestone-deep'"
          :aria-current="stop.slug === selected ? 'step' : undefined"
          @click="emit('select', stop.slug)"
        >
          <span
            class="flex size-7 shrink-0 items-center justify-center rounded-full text-sm font-bold"
            :class="i <= index ? 'bg-erenik text-white' : 'bg-white text-erenik ring-1 ring-erenik'"
            aria-hidden="true"
            >{{ official(stop.slug, i) }}</span
          >
          <span class="min-w-0 truncate font-semibold">{{ stop.name }}</span>
        </button>
      </li>
    </ol>
    <button
      type="button"
      class="mt-2 flex min-h-11 items-center gap-1 text-sm font-semibold text-erenik underline"
      @click="saveAll"
    >
      <BookmarkPlus class="size-4" aria-hidden="true" />{{ t('tour.saveAll') }}
    </button>
    <AppButton
      v-if="tour.apiSlug"
      class="mt-3"
      block
      variant="secondary"
      :to="to('tour', { slug: tour.apiSlug })"
      >{{ t('tours.fullItinerary', { n: tour.totalStops ?? stops.length }) }}</AppButton
    >
    <p class="mt-2 text-xs text-walnut-soft">
      {{ legs?.size ? t('tour.routeNoteRouted') : t('tour.routeNote') }}
    </p>
  </div>
</template>
