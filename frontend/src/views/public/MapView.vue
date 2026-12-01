<script setup lang="ts">
/**
 * The map page: an almost full-height map with floating controls and ONE contextual panel at a time
 * (place, event, guided tour, filters or saved stops). Filters, selection and view stay in the URL
 * (category, kind, place, event, view, tour, events), so links like /en/map?place=old-bridge keep working.
 *
 * Accessibility: markers are buttons; every place is also available in the List view; the phone sheet can be
 * expanded with its handle button; Escape closes the panel.
 * Privacy: the visitor's location is used only in the browser to sort and measure; it is never sent anywhere.
 */
import {
  BookmarkCheck,
  CalendarDays,
  Expand,
  Footprints,
  Info,
  Landmark,
  List,
  LocateFixed,
  Map as MapIcon,
  Mountain,
  Search,
  SlidersHorizontal,
  Shrink,
  Crosshair,
  X,
} from 'lucide-vue-next'
import {
  computed,
  defineAsyncComponent,
  nextTick,
  onBeforeUnmount,
  onMounted,
  ref,
  shallowRef,
  watch,
} from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import HeritageTourPanel from '@/components/map/HeritageTourPanel.vue'
import LandmarkCard from '@/components/map/LandmarkCard.vue'
import LeafletMap from '@/components/map/LeafletMap.vue'
import MapSheet from '@/components/map/MapSheet.vue'
import type { WalkCamera } from '@/components/map/StreetWalk.vue'
import ItineraryToggle from '@/components/itinerary/ItineraryToggle.vue'
import AppButton from '@/components/ui/AppButton.vue'
import DemoBadge from '@/components/ui/DemoBadge.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { useAsync } from '@/composables/useAsync'
import { useItinerary } from '@/composables/useItinerary'
import { useLocaleRoute } from '@/composables/useLocaleRoute'
import { useNotifications } from '@/composables/useNotifications'
import { NEARBY_RADIUS_METERS } from '@/map/config'
import { distanceMeters, nearest, type LatLng } from '@/map/geo'
import { HERITAGE_TOURS, tourStops, type HeritageTour } from '@/map/heritageTours'
import { toursApi } from '@/services/toursApi'
import { fetchWalkNetwork, routesApi } from '@/services/routesApi'
import type { NetworkData } from '@/map/walkEngine'
import { useTourProgress } from '@/composables/useTourProgress'
import { placements } from '@/map/landmarkPlacements'
import { eventDate, eventsApi } from '@/services/eventsApi'
import { publicApi } from '@/services/publicApi'
import type { LocationKind, MapMarker } from '@/types/api'
import { distanceParts } from '@/utils/format'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const { locale, to } = useLocaleRoute()
const { notify } = useNotifications()
const itinerary = useItinerary()

// --- URL state ---------------------------------------------------------------------------------------------------
const kind = computed(() =>
  route.query.kind === 'business' || route.query.kind === 'attraction' ? route.query.kind : undefined,
)
const category = computed(() => (typeof route.query.category === 'string' ? route.query.category : ''))
const selectedSlug = computed(() => (typeof route.query.place === 'string' ? route.query.place : null))
const selectedEventSlug = computed(() => (typeof route.query.event === 'string' ? route.query.event : null))
// Approved official tours come from the API; the built-in list is the fallback while none is published.
const publishedTours = useAsync(() => toursApi.list(locale.value))
const activeTourSlug = computed(() => {
  const list = publishedTours.data.value ?? []
  const wanted = typeof route.query.tour === 'string' ? route.query.tour : null
  if (wanted && list.some((x) => x.slug === wanted)) return wanted
  // Without a choice in the address, open the tour that is most complete on the map (share of stops with a place).
  const share = (x: (typeof list)[number]) => (x.stops ? x.available_stops / x.stops : 0)
  return [...list].sort((a, b) => share(b) - share(a))[0]?.slug ?? null
})
const apiTour = useAsync(async () =>
  activeTourSlug.value ? toursApi.get(locale.value, activeTourSlug.value) : null,
)
watch(locale, () => void publishedTours.run())
watch([locale, activeTourSlug], () => void apiTour.run())
const tour = computed<HeritageTour>(() => {
  const official = apiTour.data.value
  if (!official) return HERITAGE_TOURS[0]!
  return {
    id: official.slug,
    titleKey: '',
    leadKey: '',
    title: official.title,
    lead: official.summary,
    apiSlug: official.slug,
    totalStops: official.stops,
    stops: official.stop_list.filter((x) => x.place).map((x) => x.place!.slug),
    positions: Object.fromEntries(
      official.stop_list.filter((x) => x.place).map((x) => [x.place!.slug, x.position]),
    ),
  }
})
const tourTitle = computed(() => tour.value.title ?? t(tour.value.titleKey))
const tourProgress = useTourProgress()
const tourOpen = computed(() => route.query.tour === tour.value.id)
const showEvents = computed(() => route.query.events !== '0')
const cityEnabled = import.meta.env.DEV
const CityMap = defineAsyncComponent(() => import('@/components/map/CityMap.vue'))
const view = computed(() => {
  if (route.query.view === 'city' && cityEnabled) return 'city'
  return route.query.view === 'list' ? 'list' : 'map'
})

type Query = 'category' | 'place' | 'view' | 'kind' | 'event' | 'tour' | 'events'
function setQuery(next: Partial<Record<Query, string | null>>) {
  const merged: Record<string, string | null> = {
    category: category.value || null,
    kind: kind.value ?? null,
    place: selectedSlug.value,
    event: selectedEventSlug.value,
    tour: tourOpen.value ? tour.value.id : null,
    events: showEvents.value ? null : '0',
    view: view.value === 'map' ? null : view.value,
    ...next,
  }
  // One panel at a time: a place, an event or the tour.
  if (next.place) merged.event = null
  if (next.event) {
    merged.place = null
    merged.tour = null
  }
  if (next.place && tourOpen.value && !tourSlugs.value.has(next.place)) merged.tour = null
  if (next.place || next.event || next.tour) drawer.value = null
  void router.replace({
    query: Object.fromEntries(Object.entries(merged).filter(([, v]) => v)) as Record<string, string>,
  })
}

// --- data --------------------------------------------------------------------------------------------------------
const categories = useAsync(() => publicApi.categories(locale.value, kind.value))
const markers = useAsync(() =>
  kind.value
    ? publicApi.map(locale.value, category.value || undefined, kind.value)
    : publicApi.map(locale.value, category.value || undefined),
)
watch([locale, kind], () => void categories.run())
watch([locale, kind, category], () => void markers.run())
const items = computed<MapMarker[]>(() =>
  markers.loading.value || markers.error.value ? [] : (markers.data.value ?? []),
)
const selected = computed(() => items.value.find((m) => m.slug === selectedSlug.value) ?? null)

// Events on the city map: published upcoming/ongoing ones only, the soonest 12, so the map is not crowded.
const MAX_EVENT_MARKERS = 12
const events = useAsync(async () =>
  (await eventsApi.list(locale.value, '', '', '', 1)).slice(0, MAX_EVENT_MARKERS),
)
watch(locale, () => void events.run())
const eventItems = computed(() => (showEvents.value ? (events.data.value ?? []) : []))
const selectedEvent = computed(
  () => (events.data.value ?? []).find((e) => e.slug === selectedEventSlug.value) ?? null,
)

const placement = computed(
  () =>
    placements.find((p) => p.slug === selectedSlug.value && items.value.some((m) => m.slug === p.slug)) ??
    placements.find((p) => items.value.some((m) => m.slug === p.slug)),
)
const tourList = computed(() => tourStops(tour.value, items.value))
// Selecting a stop of an official tour on the map moves the visitor's tour progress there.
watch(selectedSlug, (slug) => {
  const official = apiTour.data.value
  if (!tourOpen.value || !official || !slug) return
  const stop = official.stop_list.find((x) => x.place?.slug === slug)
  if (stop) tourProgress.go(official.slug, stop.position)
})
const tourSlugs = computed(() => new Set(tourList.value.map((s) => s.slug)))
// Walking legs of the open official tour, along mapped ways only (legs without a mapped route are not drawn).
const tourRoute = useAsync(
  async () =>
    tourOpen.value && apiTour.data.value ? routesApi.tour(locale.value, apiTour.data.value.slug) : null,
  { immediate: false },
)
watch([tourOpen, () => apiTour.data.value?.slug], () => void tourRoute.run(), { immediate: true })
const tourLegs = computed(() => {
  const legs = new Map<number, { distance_m: number; duration_min: number }>()
  if (!tourOpen.value) return legs
  for (const leg of tourRoute.data.value?.legs ?? []) if (leg.route) legs.set(leg.to_position, leg.route)
  return legs
})
const routePaths = computed(() =>
  tourOpen.value
    ? (tourRoute.data.value?.legs ?? []).flatMap((leg) => (leg.route ? [leg.route.geometry] : []))
    : [],
)

// --- panels ------------------------------------------------------------------------------------------------------
type Drawer = 'filters' | 'itinerary' | 'search'
const drawer = ref<Drawer | null>(null)
const panel = computed<Drawer | 'tour' | 'place' | 'event' | null>(() => {
  if (drawer.value && drawer.value !== 'search') return drawer.value
  if (tourOpen.value && tourList.value.length) return 'tour'
  if (selected.value) return 'place'
  if (selectedEvent.value) return 'event'
  return null
})
function closePanel() {
  if (drawer.value) drawer.value = null
  else setQuery({ place: null, event: null, tour: null })
}
function toggleDrawer(name: Drawer) {
  drawer.value = drawer.value === name ? null : name
}
// While places are still loading, the tour's availability is unknown: open it once they arrive.
let tourRequested = false
function openTour() {
  if (markers.loading.value) {
    tourRequested = true
    return
  }
  tourRequested = false
  if (!tourList.value.length) {
    notify('info', t('mapUi.tourUnavailable'))
    return
  }
  setQuery({
    tour: tour.value.id,
    place:
      selectedSlug.value && tourSlugs.value.has(selectedSlug.value)
        ? selectedSlug.value
        : tourList.value[0]!.slug,
  })
}
watch(
  () => markers.loading.value,
  (loading) => {
    if (!loading && tourRequested) openTour()
  },
)

const activeFilters = computed(() => (kind.value ? 1 : 0) + (category.value ? 1 : 0))

// --- search ------------------------------------------------------------------------------------------------------
const search = ref('')
const searchOpen = ref(false)
const matches = computed(() => {
  const q = search.value.trim().toLocaleLowerCase()
  if (!q) return []
  return items.value.filter((p) => p.name.toLocaleLowerCase().includes(q)).slice(0, 6)
})
function choose(slug: string) {
  search.value = ''
  searchOpen.value = false
  setQuery({ place: slug })
}

// --- location ----------------------------------------------------------------------------------------------------
const user = ref<LatLng | null>(null)
const locating = ref(false)
const locationError = ref(false)
function locate() {
  if (!('geolocation' in navigator)) {
    locationError.value = true
    return
  }
  locating.value = true
  locationError.value = false
  navigator.geolocation.getCurrentPosition(
    (position) => {
      user.value = { latitude: position.coords.latitude, longitude: position.coords.longitude }
      locating.value = false
    },
    () => {
      locationError.value = true
      locating.value = false
    },
    { enableHighAccuracy: true, timeout: 10_000, maximumAge: 60_000 },
  )
}
function distanceLabel(meters: number): string {
  const parts = distanceParts(meters)
  return t(parts.key, { n: parts.n })
}
function fromUser(marker: LatLng): string | null {
  return user.value ? t('map.fromYou', { distance: distanceLabel(distanceMeters(user.value, marker)) }) : null
}
const nearbyPlaces = computed(() =>
  selected.value ? nearest(items.value, selected.value, { limit: 3, radius: NEARBY_RADIUS_METERS }) : [],
)
const listed = computed(() =>
  user.value
    ? [...items.value].sort((a, b) => distanceMeters(user.value!, a) - distanceMeters(user.value!, b))
    : items.value,
)

// --- map instances and camera ----------------------------------------------------------------------------------
const leaflet = ref<InstanceType<typeof LeafletMap> | null>(null)
const leafletMounted = ref(view.value === 'map')
watch(view, (mode) => {
  if (mode === 'map') leafletMounted.value = true
})
watch(
  view,
  (mode) => {
    if (mode === 'map') leaflet.value?.invalidate()
  },
  { flush: 'post' },
)
const city = ref<({ overview: () => void; openModel: () => void } & WalkCamera) | null>(null)
// Street-level virtual walk (3D view only). The walking network loads on first use.
const StreetWalk = defineAsyncComponent(() => import('@/components/map/StreetWalk.vue'))
const walking = ref(false)
const walkNetwork = shallowRef<NetworkData | null>(null)
const walkLoading = ref(false)
const walkHeading = ref(0)
async function startWalk() {
  if (view.value !== 'city' || !city.value) return
  walkLoading.value = true
  try {
    walkNetwork.value ??= await fetchWalkNetwork()
    drawer.value = null
    if (!tourOpen.value) setQuery({ place: null, event: null })
    walkHeading.value = 0
    walking.value = true
  } catch {
    notify('error', t('walk.unavailable'))
  } finally {
    walkLoading.value = false
  }
}
watch(view, (next) => {
  if (next !== 'city') walking.value = false
})
// Links such as /en/map?view=city&tour=…&walk=1 (tour page, home page) open the street walk directly.
function onCityReady() {
  if (route.query.walk !== '1') return
  const rest = { ...route.query }
  delete rest.walk
  void router.replace({ query: rest })
  void startWalk()
}
const stage = ref<HTMLElement>()
const wide = ref(true)
let widthQuery: MediaQueryList | undefined
const syncWidth = () => (wide.value = !!widthQuery?.matches)
const fullscreen = ref(false)
const syncFullscreen = () => (fullscreen.value = document.fullscreenElement === stage.value)
// Escape closes the open panel from anywhere on the page (not while typing in search or inside the 3D viewer).
function onKey(event: KeyboardEvent) {
  if (event.key !== 'Escape' || !panel.value || event.defaultPrevented) return
  const target = event.target
  if (target instanceof Element && target.closest('input, [role="dialog"]')) return
  closePanel()
}
onMounted(() => {
  window.addEventListener('keydown', onKey)
  widthQuery = window.matchMedia?.('(min-width: 768px)')
  syncWidth()
  widthQuery?.addEventListener?.('change', syncWidth)
  document.addEventListener('fullscreenchange', syncFullscreen)
})
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKey)
  widthQuery?.removeEventListener?.('change', syncWidth)
  document.removeEventListener('fullscreenchange', syncFullscreen)
})
// The camera centres selections in the part of the map the panel leaves visible.
const padding = computed(() =>
  panel.value
    ? wide.value
      ? { left: 400 }
      : { bottom: Math.round((stage.value?.clientHeight ?? 700) * 0.42) }
    : {},
)
function recenter() {
  if (view.value === 'city') city.value?.overview()
  else leaflet.value?.fitAll()
}
async function toggleFullscreen() {
  try {
    if (document.fullscreenElement) await document.exitFullscreen()
    else await stage.value?.requestFullscreen?.()
  } catch {
    // Fullscreen can be refused (iframe, iOS Safari); the map still works.
  }
}
async function switchView(next: 'map' | 'city' | 'list') {
  setQuery({ view: next === 'map' ? null : next })
  await nextTick()
  if (next === 'map') leaflet.value?.invalidate()
}
async function showOnMap(slug: string) {
  setQuery({ view: null, place: slug })
  await nextTick()
  leaflet.value?.invalidate()
}

// A selected place that is filtered out (or unpublished) is simply deselected.
watch(items, (list) => {
  if (
    !markers.loading.value &&
    !markers.error.value &&
    selectedSlug.value &&
    !list.some((m) => m.slug === selectedSlug.value)
  )
    setQuery({ place: null })
})
const titleId = computed(() =>
  panel.value === 'place'
    ? `place-${selected.value?.slug}`
    : panel.value === 'event'
      ? 'event-title'
      : `${panel.value}-title`,
)
const demoShown = computed(() => items.value.some((m) => m.is_demo))
const control =
  'flex size-11 items-center justify-center rounded-full bg-white/95 text-walnut shadow-[0_2px_10px_rgb(56_31_21/0.16)] ring-1 ring-stone backdrop-blur hover:bg-white disabled:opacity-50'
</script>

<template>
  <div class="flex flex-col">
    <h1 class="sr-only">{{ t('map.title') }}</h1>

    <!-- Map stage: the visitor's whole screen below the header (and above the phone navigation). -->
    <div
      v-show="view !== 'list'"
      ref="stage"
      class="relative h-[calc(100dvh-4.6rem-var(--sn-visitor-nav))] min-h-[26rem] overflow-hidden bg-limestone-deep lg:h-[calc(100dvh-4.6rem)]"
      :class="{ 'h-dvh!': fullscreen }"
    >
      <CityMap
        v-if="view === 'city' && !markers.loading.value && !events.loading.value"
        ref="city"
        :key="locale + ':' + placement?.slug + ':' + showEvents"
        :places="items"
        :placement="placement"
        :landmark="items.find((m) => m.slug === placement?.slug)"
        :selected="!!placement && selectedSlug === placement.slug"
        :selected-slug="selectedSlug"
        :events="eventItems"
        :selected-event="selectedEventSlug"
        :padding="padding"
        :paths="routePaths"
        @select="(slug) => setQuery({ place: slug })"
        @select-event="(slug) => setQuery({ event: slug })"
        @fallback="setQuery({ view: null })"
        @ready="onCityReady"
      />
      <LeafletMap
        v-if="leafletMounted"
        v-show="view === 'map'"
        ref="leaflet"
        :markers="items"
        :selected="selectedSlug"
        :user="user"
        :label="t('map.regionLabel')"
        :you-are-here="t('map.youAreHere')"
        :paths="routePaths"
        @select="(slug) => setQuery({ place: slug })"
      />
      <p class="sr-only">{{ t('map.keyboardHint') }}</p>

      <!-- Top: search, filters and the 2D / 3D / List switch. -->
      <div
        v-show="!walking"
        class="pointer-events-none absolute inset-x-2 top-2 z-[1050] flex items-start gap-2 md:inset-x-3 md:top-3"
        :class="{ 'md:left-[25.25rem]': panel }"
      >
        <div class="pointer-events-auto relative min-w-0 flex-1 md:max-w-sm">
          <label class="sr-only" for="map-search">{{ t('mapUi.search') }}</label>
          <Search
            class="pointer-events-none absolute top-1/2 left-3.5 z-10 size-4 -translate-y-1/2 text-walnut-soft"
            aria-hidden="true"
          />
          <input
            id="map-search"
            v-model="search"
            type="search"
            autocomplete="off"
            :placeholder="wide ? t('mapUi.searchPlaceholder') : t('explore.search')"
            class="h-12 w-full rounded-full border-0 bg-white/95 pr-4 pl-10 shadow-[0_4px_18px_rgb(56_31_21/0.16)] ring-1 ring-stone backdrop-blur focus:ring-2 focus:ring-erenik"
            role="combobox"
            :aria-expanded="!!matches.length || (!!search.trim() && searchOpen)"
            aria-controls="map-search-results"
            @focus="searchOpen = true"
            @keydown.esc="search = ''"
            @keydown.enter.prevent="matches[0] && choose(matches[0].slug)"
          />
          <ul
            v-if="search.trim()"
            id="map-search-results"
            role="listbox"
            class="absolute inset-x-0 top-14 max-h-72 overflow-auto rounded-2xl bg-white p-1 shadow-[var(--sn-shadow-float)] ring-1 ring-stone"
          >
            <li v-for="p in matches" :key="p.slug" role="option" :aria-selected="false">
              <button
                type="button"
                class="flex min-h-11 w-full flex-col justify-center rounded-xl px-3 text-left hover:bg-limestone-deep"
                @click="choose(p.slug)"
              >
                <span class="font-semibold">{{ p.name }}</span>
                <span class="text-xs text-walnut-soft">{{ p.category.name }}</span>
              </button>
            </li>
            <li v-if="!matches.length" class="px-3 py-2 text-walnut-soft">{{ t('mapUi.noMatches') }}</li>
          </ul>
        </div>
        <button
          type="button"
          class="pointer-events-auto relative flex h-12 shrink-0 items-center gap-2 rounded-full bg-white/95 px-3 font-semibold shadow-[0_4px_18px_rgb(56_31_21/0.16)] ring-1 ring-stone backdrop-blur md:px-4"
          :aria-expanded="drawer === 'filters'"
          @click="toggleDrawer('filters')"
        >
          <SlidersHorizontal class="size-4" aria-hidden="true" />
          <span class="max-md:sr-only">{{ t('mapUi.filters') }}</span>
          <span
            v-if="activeFilters"
            class="absolute -top-1 -right-1 grid size-5 place-items-center rounded-full bg-erenik text-xs text-white"
            >{{ activeFilters }}<span class="sr-only"> {{ t('mapUi.activeFilters') }}</span></span
          >
        </button>
        <div
          role="group"
          :aria-label="t('map.viewLabel')"
          class="pointer-events-auto ml-auto flex h-12 shrink-0 rounded-full bg-white/95 p-1 shadow-[0_4px_18px_rgb(56_31_21/0.16)] ring-1 ring-stone backdrop-blur"
        >
          <button
            type="button"
            class="flex items-center gap-1 rounded-full px-3 text-sm font-semibold"
            :class="view === 'map' ? 'bg-erenik text-white' : ''"
            :aria-pressed="view === 'map'"
            @click="switchView('map')"
          >
            <MapIcon class="size-4" aria-hidden="true" /><span class="max-sm:sr-only">2D</span>
            <span class="sr-only">{{ t('map.showMap') }}</span>
          </button>
          <button
            v-if="cityEnabled"
            type="button"
            class="flex items-center gap-1 rounded-full px-3 text-sm font-semibold"
            :class="view === 'city' ? 'bg-erenik text-white' : ''"
            :aria-pressed="view === 'city'"
            @click="switchView('city')"
          >
            <Mountain class="size-4" aria-hidden="true" />3D
          </button>
          <button
            type="button"
            class="flex items-center gap-1 rounded-full px-3 text-sm font-semibold"
            :aria-pressed="false"
            @click="switchView('list')"
          >
            <List class="size-4" aria-hidden="true" /><span class="max-sm:sr-only">{{
              t('map.showList')
            }}</span>
          </button>
        </div>
      </div>

      <!-- Right rail: tours, events, saved stops, location, recentre, fullscreen. -->
      <div
        v-show="!walking"
        class="absolute top-[4.25rem] right-2 z-[1040] flex flex-col gap-2 md:top-[4.75rem] md:right-3"
        role="toolbar"
        aria-orientation="vertical"
        :aria-label="t('mapUi.controls')"
      >
        <button
          type="button"
          :class="[control, tourOpen ? 'bg-walnut! text-white' : '']"
          :aria-pressed="tourOpen"
          :title="tourTitle"
          @click="tourOpen ? setQuery({ tour: null }) : openTour()"
        >
          <Landmark class="size-5" aria-hidden="true" /><span class="sr-only">{{ tourTitle }}</span>
        </button>
        <button
          v-if="view === 'city'"
          type="button"
          :class="[control, showEvents ? 'text-ochre' : 'text-walnut-soft']"
          :aria-pressed="showEvents"
          :title="t('mapUi.events', { n: (events.data.value ?? []).length })"
          @click="setQuery({ events: showEvents ? '0' : null, event: null })"
        >
          <CalendarDays class="size-5" aria-hidden="true" />
          <span class="sr-only">{{ t('mapUi.events', { n: (events.data.value ?? []).length }) }}</span>
        </button>
        <button
          type="button"
          :class="[control, 'relative']"
          :aria-expanded="drawer === 'itinerary'"
          :title="t('mapUi.myItinerary')"
          @click="toggleDrawer('itinerary')"
        >
          <BookmarkCheck class="size-5" aria-hidden="true" /><span class="sr-only">{{
            t('mapUi.myItinerary')
          }}</span>
          <span
            v-if="itinerary.stops.value.length"
            class="absolute -top-1 -right-1 grid size-5 place-items-center rounded-full bg-success text-xs font-bold text-white"
            aria-hidden="true"
            >{{ itinerary.stops.value.length }}</span
          >
        </button>
        <button
          v-if="view !== 'city'"
          type="button"
          :class="control"
          :disabled="locating"
          :title="t('map.locationPrivacy')"
          @click="locate"
        >
          <LocateFixed class="size-5 text-erenik" aria-hidden="true" />
          <span class="sr-only">{{ locating ? t('map.locating') : t('map.locate') }}</span>
        </button>
        <button
          v-if="view === 'city'"
          type="button"
          :class="control"
          :disabled="walkLoading"
          :title="t('walk.startHint')"
          data-testid="street-walk-start"
          @click="startWalk"
        >
          <Footprints class="size-5 text-erenik" aria-hidden="true" /><span class="sr-only">{{
            t('walk.start')
          }}</span>
        </button>
        <button type="button" :class="control" :title="t('mapUi.recenter')" @click="recenter">
          <Crosshair class="size-5" aria-hidden="true" /><span class="sr-only">{{
            t('mapUi.recenter')
          }}</span>
        </button>
        <button
          type="button"
          :class="control"
          :aria-pressed="fullscreen"
          :title="t('mapUi.fullscreen')"
          @click="toggleFullscreen"
        >
          <component :is="fullscreen ? Shrink : Expand" class="size-5" aria-hidden="true" />
          <span class="sr-only">{{ t('mapUi.fullscreen') }}</span>
        </button>
      </div>

      <!-- Bottom-left: count and honest disclosure (hidden behind an open phone sheet). -->
      <div
        v-if="!(panel && !wide) && !walking"
        class="absolute bottom-3 left-3 z-[1000] flex max-w-[calc(100%-6rem)] flex-wrap items-center gap-2"
        :class="{ 'md:left-[25.25rem]': panel }"
      >
        <p
          v-if="markers.data.value && !markers.loading.value && !markers.error.value"
          class="rounded-full bg-white/95 px-3 py-1.5 text-sm font-semibold shadow ring-1 ring-stone"
          aria-live="polite"
        >
          {{ t('map.count', { n: items.length }, items.length) }}
        </p>
        <LoadingState v-else-if="markers.loading.value" class="rounded-full bg-white/95 px-3 !py-1" />
        <details
          v-if="view === 'city'"
          class="group rounded-2xl bg-white/95 text-sm shadow ring-1 ring-stone"
        >
          <summary class="flex min-h-9 cursor-pointer list-none items-center gap-1.5 px-3">
            <Info class="size-4 text-info" aria-hidden="true" />{{ t('mapUi.approximate') }}
          </summary>
          <p class="max-w-xs px-3 pb-2 text-xs text-walnut-soft">{{ t('mapUi.approximateNote') }}</p>
        </details>
        <span
          v-if="demoShown"
          class="rounded-full bg-ochre-light px-3 py-1.5 text-xs font-semibold text-ochre"
          >{{ t('mapUi.demoNotice') }}</span
        >
      </div>

      <ErrorState
        v-if="markers.error.value"
        class="absolute inset-x-3 top-20 z-[1060] md:left-auto md:w-96"
        :error="markers.error.value"
        retryable
        @retry="markers.run"
      />
      <p
        v-if="locationError"
        role="alert"
        class="absolute inset-x-3 top-20 z-[1060] rounded-xl bg-ochre-light px-3 py-2 text-sm shadow md:left-auto md:w-96"
      >
        {{ t('map.locationDenied') }}
      </p>
      <p
        v-if="markers.data.value && !markers.loading.value && !markers.error.value && !items.length"
        class="absolute inset-x-3 top-20 z-[1000] rounded-xl bg-white px-3 py-2 shadow ring-1 ring-stone md:left-auto md:w-96"
      >
        {{ t('map.empty') }}
      </p>

      <StreetWalk
        v-if="walking && city && walkNetwork"
        :camera="city"
        :network="walkNetwork"
        :places="items"
        :guided="tourOpen ? routePaths : []"
        :guided-title="tourTitle"
        :fullscreen="fullscreen"
        :heading="walkHeading"
        @exit="walking = false"
        @fullscreen="toggleFullscreen"
      />

      <!-- The single contextual panel. -->
      <MapSheet
        v-if="panel && !walking"
        :labelledby="titleId"
        :accent="panel === 'event' ? 'ochre' : panel === 'tour' ? 'walnut' : 'brand'"
        @close="closePanel"
      >
        <LandmarkCard
          v-if="panel === 'place' && selected"
          :marker="selected"
          :title-id="titleId"
          :model-in-map="view === 'city' && placement?.slug === selected.slug"
          :nearby="nearbyPlaces"
          :distance-label="distanceLabel"
          :from-user="fromUser(selected)"
          @select="(slug) => setQuery({ place: slug })"
          @open-model="city?.openModel()"
        />
        <article v-else-if="panel === 'event' && selectedEvent">
          <p class="flex items-center gap-2 text-sm font-semibold text-ochre">
            <CalendarDays class="size-4" aria-hidden="true" />{{
              t('events.category.' + selectedEvent.category)
            }}
            <DemoBadge v-if="selectedEvent.is_demo" />
          </p>
          <h2 id="event-title" class="mt-1 text-2xl leading-tight">{{ selectedEvent.title }}</h2>
          <p class="mt-2">{{ selectedEvent.summary }}</p>
          <p class="mt-2 text-sm">
            <time :datetime="selectedEvent.start_at">{{
              eventDate(selectedEvent.start_at, locale, selectedEvent.timezone)
            }}</time>
            – {{ eventDate(selectedEvent.end_at, locale, selectedEvent.timezone) }}
          </p>
          <p class="text-sm text-walnut-soft">{{ selectedEvent.venue }}</p>
          <div class="mt-4 grid gap-2">
            <AppButton block :to="to('event', { slug: selectedEvent.slug })">{{
              t('map.viewEvent')
            }}</AppButton>
            <AppButton
              v-if="selectedEvent.series"
              block
              variant="secondary"
              :to="to('festival', { series: selectedEvent.series })"
              >{{ t('festival.partOf') }}</AppButton
            >
            <ItineraryToggle
              block
              :stop="{ kind: 'event', slug: selectedEvent.slug, name: selectedEvent.title }"
            />
          </div>
        </article>
        <HeritageTourPanel
          v-else-if="panel === 'tour'"
          :tour="tour"
          :places="items"
          :selected="selectedSlug"
          :legs="tourLegs"
          :can-walk="view === 'city'"
          @walk="startWalk"
          @select="(slug) => setQuery({ place: slug })"
        />
        <div v-else-if="panel === 'filters'">
          <h2 id="filters-title" class="text-2xl">{{ t('mapUi.filters') }}</h2>
          <fieldset class="mt-3">
            <legend class="font-semibold">{{ t('locations.type') }}</legend>
            <div class="mt-2 flex flex-wrap gap-2">
              <button
                v-for="option in [
                  { label: 'all', value: undefined },
                  { label: 'attractions', value: 'attraction' },
                  { label: 'businesses', value: 'business' },
                ] as { label: string; value: LocationKind | undefined }[]"
                :key="option.label"
                type="button"
                class="min-h-11 rounded-full border px-4"
                :class="
                  kind === option.value ? 'border-erenik bg-erenik text-white' : 'border-stone-dark bg-white'
                "
                :aria-pressed="kind === option.value"
                @click="setQuery({ kind: option.value ?? null, category: null, place: null })"
              >
                {{ t('locations.' + option.label) }}
              </button>
            </div>
          </fieldset>
          <fieldset class="mt-5">
            <legend class="font-semibold">{{ t('explore.filterLabel') }}</legend>
            <div class="mt-2 flex flex-wrap gap-2">
              <button
                type="button"
                class="min-h-11 rounded-full border px-4"
                :class="!category ? 'border-erenik bg-erenik text-white' : 'border-stone-dark bg-white'"
                :aria-pressed="!category"
                @click="setQuery({ category: null, place: null })"
              >
                {{ t('explore.allCategories') }}
              </button>
              <button
                v-for="c in (categories.data.value ?? []).filter((c) => c.place_count > 0)"
                :key="c.slug"
                type="button"
                class="min-h-11 rounded-full border px-4"
                :class="
                  category === c.slug ? 'border-erenik bg-erenik text-white' : 'border-stone-dark bg-white'
                "
                :aria-pressed="category === c.slug"
                @click="setQuery({ category: c.slug, place: null })"
              >
                {{ c.name }}
              </button>
            </div>
          </fieldset>
          <label v-if="cityEnabled" class="mt-5 flex min-h-11 items-center gap-2">
            <input
              type="checkbox"
              class="size-5 accent-ochre"
              :checked="showEvents"
              @change="setQuery({ events: showEvents ? '0' : null, event: null })"
            />
            {{ t('mapUi.events', { n: (events.data.value ?? []).length }) }}
          </label>
          <AppButton class="mt-5" block @click="drawer = null">{{
            t('mapUi.showResults', { n: items.length }, items.length)
          }}</AppButton>
        </div>
        <div v-else-if="panel === 'itinerary'">
          <h2 id="itinerary-title" class="text-2xl">{{ t('mapUi.myItinerary') }}</h2>
          <p v-if="!itinerary.stops.value.length" class="mt-2 text-walnut-soft">
            {{ t('mapUi.itineraryEmpty') }}
          </p>
          <ul v-else class="mt-3 divide-y divide-stone">
            <li
              v-for="stop in itinerary.stops.value"
              :key="stop.kind + stop.slug"
              class="flex items-center gap-2 py-1"
            >
              <button
                type="button"
                class="min-h-11 min-w-0 flex-1 truncate text-left font-semibold text-erenik"
                @click="
                  stop.kind === 'place' ? setQuery({ place: stop.slug }) : setQuery({ event: stop.slug })
                "
              >
                {{ stop.name }}
              </button>
              <button
                type="button"
                class="flex size-11 items-center justify-center rounded-full hover:bg-limestone-deep"
                :aria-label="t('itinerary.removeNamed', { name: stop.name })"
                @click="itinerary.remove(stop.kind, stop.slug)"
              >
                <X class="size-4" aria-hidden="true" />
              </button>
            </li>
          </ul>
          <AppButton v-if="itinerary.stops.value.length" class="mt-4" block :to="to('plan')">{{
            t('mapUi.planWithStops')
          }}</AppButton>
        </div>
      </MapSheet>
    </div>

    <!-- List view: the same places, fully usable without the map. -->
    <section
      v-if="view === 'list'"
      class="mx-auto w-full max-w-3xl px-4 py-6 sm:px-6"
      :aria-label="t('map.showList')"
    >
      <div class="mb-4 flex flex-wrap items-center gap-2">
        <AppButton variant="secondary" @click="switchView(cityEnabled ? 'city' : 'map')">
          <MapIcon class="size-4" aria-hidden="true" />{{ t('mapUi.backToMap') }}
        </AppButton>
        <AppButton variant="secondary" @click="locate">
          <LocateFixed class="size-4" aria-hidden="true" />{{
            locating ? t('map.locating') : t('map.locate')
          }}
        </AppButton>
        <p class="ml-auto text-sm text-walnut-soft">
          {{ t('map.count', { n: items.length }, items.length) }}
        </p>
      </div>
      <div class="mb-4 flex flex-wrap gap-2" role="group" :aria-label="t('explore.filterLabel')">
        <button
          v-for="option in [
            { label: 'all', value: undefined },
            { label: 'attractions', value: 'attraction' },
            { label: 'businesses', value: 'business' },
          ] as { label: string; value: LocationKind | undefined }[]"
          :key="option.label"
          type="button"
          class="min-h-11 rounded-full border px-4 text-sm"
          :class="kind === option.value ? 'border-erenik bg-erenik text-white' : 'border-stone-dark bg-white'"
          :aria-pressed="kind === option.value"
          @click="setQuery({ kind: option.value ?? null, category: null, place: null })"
        >
          {{ t('locations.' + option.label) }}
        </button>
      </div>
      <label class="mb-4 flex max-w-xs flex-col gap-1">
        <span class="text-sm font-semibold">{{ t('explore.filterLabel') }}</span>
        <select
          class="interactive-field px-3"
          :value="category"
          @change="setQuery({ category: ($event.target as HTMLSelectElement).value || null, place: null })"
        >
          <option value="">{{ t('explore.allCategories') }}</option>
          <option
            v-for="c in (categories.data.value ?? []).filter((c) => c.place_count > 0)"
            :key="c.slug"
            :value="c.slug"
          >
            {{ c.name }}
          </option>
        </select>
      </label>
      <p v-if="locationError" role="alert" class="mb-3 rounded-xl bg-ochre-light px-3 py-2 text-sm">
        {{ t('map.locationDenied') }}
      </p>
      <LoadingState v-if="markers.loading.value" />
      <p v-else-if="!items.length" class="text-walnut-soft">{{ t('map.empty') }}</p>
      <ul v-else class="divide-y divide-stone border-y border-stone">
        <li v-for="marker in listed" :key="marker.slug" class="flex flex-wrap items-center gap-3 py-3">
          <div class="min-w-0 flex-1">
            <p class="text-sm text-walnut-soft">
              {{ marker.category.name
              }}<template v-if="marker.kind === 'business'"> · {{ t('locations.businessLabel') }}</template
              ><template v-if="fromUser(marker)">, {{ fromUser(marker) }}</template>
            </p>
            <RouterLink
              :to="to('place', { slug: marker.slug })"
              class="font-medium text-erenik hover:underline"
            >
              {{ marker.name }}
            </RouterLink>
          </div>
          <AppButton variant="secondary" @click="showOnMap(marker.slug)">{{ t('map.showOnMap') }}</AppButton>
        </li>
      </ul>
    </section>
  </div>
</template>
