<script setup lang="ts">
/**
 * An official guided tour: the approved itinerary with the official schedule, the visitor's progress (kept in this
 * browser), and actions that each do exactly what they say. Stops whose information the Municipality is still
 * completing are listed (never hidden) without a link. Walking legs between stops follow mapped pedestrian ways;
 * physical navigation (real location) is its own page, separate from the virtual tour on the map.
 */
import {
  ArrowLeft,
  BookmarkPlus,
  Check,
  ChevronLeft,
  ChevronRight,
  Clock,
  Footprints,
  Landmark,
  Map as MapIcon,
  Navigation,
  Pause,
  Play,
  RotateCcw,
} from 'lucide-vue-next'
import { computed, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import AppButton from '@/components/ui/AppButton.vue'
import DemoBadge from '@/components/ui/DemoBadge.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { useAsync } from '@/composables/useAsync'
import { useItinerary } from '@/composables/useItinerary'
import { useLocaleRoute } from '@/composables/useLocaleRoute'
import { useNotifications } from '@/composables/useNotifications'
import { useTourProgress } from '@/composables/useTourProgress'
import { formatDistance, routesApi, type TourLeg } from '@/services/routesApi'
import { clockOffset, toursApi, type PublicStop } from '@/services/toursApi'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const { locale, to } = useLocaleRoute()
const { notify } = useNotifications()
const itinerary = useItinerary()
const progress = useTourProgress()
const slug = computed(() => String(route.params.slug))
const tour = useAsync(() => toursApi.get(locale.value, slug.value))
watch([locale, slug], () => void tour.run())
// Walking legs between consecutive stops that have a place (mapped ways only; a missing leg says so).
const walk = useAsync(() => routesApi.tour(locale.value, slug.value))
const streetWalk = import.meta.env.DEV // the 3D city view (street walk) is enabled in development builds
watch([locale, slug], () => void walk.run())
const legTo = computed(() => {
  const legs = new Map<number, TourLeg>()
  for (const leg of walk.data.value?.legs ?? []) legs.set(leg.to_position, leg)
  return legs
})

const stops = computed(() => tour.data.value?.stop_list ?? [])
const state = computed(() => progress.get(slug.value))
const current = computed(() => stops.value.find((s) => s.position === state.value.position) ?? stops.value[0])
const percent = computed(() => (stops.value.length ? (state.value.position / stops.value.length) * 100 : 0))
const duration = computed(() => {
  const data = tour.data.value
  if (!data?.min_minutes) return null
  return data.max_minutes && data.max_minutes !== data.min_minutes
    ? t('tours.durationRange', { min: data.min_minutes, max: data.max_minutes })
    : t('common.minutes', { n: data.min_minutes })
})
watch(
  () => tour.data.value?.title,
  (title) => {
    if (title) document.title = `${title} – ${t('app.name')}`
  },
)

function go(step: number) {
  const next = Math.min(stops.value.length, Math.max(1, state.value.position + step))
  progress.go(slug.value, next)
}
function mapStop(stop: PublicStop | undefined): string | undefined {
  // The map highlights places; if this stop has none yet, use the next stop that has one.
  const ordered = stops.value.filter((s) => s.place && s.position >= (stop?.position ?? 1))
  return (ordered[0] ?? stops.value.find((s) => s.place))?.place?.slug
}
async function startVirtual() {
  progress.start(slug.value)
  const place = mapStop(current.value)
  await router.push({
    ...to('map'),
    query: {
      tour: slug.value,
      ...(place ? { place } : {}),
      ...(import.meta.env.DEV ? { view: 'city' } : {}),
    },
  })
}
function addAll() {
  const available = stops.value.filter((s) => s.place)
  const added = available.filter((s) =>
    itinerary.add({ kind: 'place', slug: s.place!.slug, name: s.place!.name }),
  )
  if (added.length < available.length) notify('error', t('itinerary.full'))
  else
    notify(
      'success',
      t('tours.addedToItinerary', { n: added.length, pending: stops.value.length - available.length }),
    )
}
function historyLink(stop: PublicStop) {
  if (!stop.place) return null
  return stop.place.has_heritage
    ? to('heritage', { slug: stop.place.slug })
    : to('place', { slug: stop.place.slug })
}
</script>

<template>
  <div class="mx-auto max-w-5xl px-4 py-6 sm:px-6 sm:py-8">
    <RouterLink :to="to('tours')" class="inline-flex min-h-11 items-center gap-1 text-erenik hover:underline">
      <ArrowLeft class="size-4" aria-hidden="true" />{{ t('tours.all') }}
    </RouterLink>
    <LoadingState v-if="tour.loading.value && !tour.data.value" />
    <section v-else-if="tour.error.value?.status === 404" class="max-w-xl py-10">
      <h1 class="text-3xl">{{ t('tours.notFound') }}</h1>
      <AppButton class="mt-6" :to="to('tours')">{{ t('tours.all') }}</AppButton>
    </section>
    <ErrorState
      v-else-if="tour.error.value"
      class="mt-6"
      :error="tour.error.value"
      retryable
      @retry="tour.run"
    />

    <article v-else-if="tour.data.value" class="mt-2">
      <header class="rounded-[var(--sn-radius-editorial)] bg-walnut px-5 py-8 text-white sm:px-10">
        <p class="font-semibold tracking-wide text-ochre-light uppercase">{{ t('tours.kicker') }}</p>
        <h1 class="mt-1 text-3xl sm:text-4xl">{{ tour.data.value.title }}</h1>
        <p class="mt-3 max-w-2xl text-lg text-limestone">{{ tour.data.value.summary }}</p>
        <p class="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-sm text-limestone">
          <span v-if="duration" class="inline-flex items-center gap-1"
            ><Clock class="size-4" aria-hidden="true" />{{ duration }}</span
          >
          <span>{{ t('tours.stopsCount', { n: tour.data.value.stops }, tour.data.value.stops) }}</span>
          <span v-if="tour.data.value.available_stops < tour.data.value.stops">{{
            t('tours.availableCount', { n: tour.data.value.available_stops })
          }}</span>
        </p>
        <div class="mt-5 flex flex-wrap gap-2">
          <AppButton :disabled="!tour.data.value.available_stops" @click="startVirtual">
            <MapIcon class="size-4" aria-hidden="true" />{{
              state.started && !state.completed ? t('tours.continueVirtual') : t('tours.startVirtual')
            }}
          </AppButton>
          <AppButton
            v-if="streetWalk && walk.data.value?.legs.some((leg) => leg.route)"
            variant="secondary"
            :to="{ ...to('map'), query: { view: 'city', tour: slug, walk: '1' } }"
            data-testid="tour-street-walk"
          >
            <Footprints class="size-4" aria-hidden="true" />{{ t('tour.walkRoute') }}
          </AppButton>
          <AppButton
            variant="secondary"
            :disabled="!tour.data.value.available_stops"
            :to="tour.data.value.available_stops ? to('tour-navigate', { slug }) : undefined"
          >
            <Navigation class="size-4" aria-hidden="true" />{{ t('tours.startNavigation') }}
          </AppButton>
          <AppButton variant="secondary" :disabled="!tour.data.value.available_stops" @click="addAll">
            <BookmarkPlus class="size-4" aria-hidden="true" />{{ t('tours.addToItinerary') }}
          </AppButton>
        </div>
        <p class="mt-3 max-w-2xl text-sm text-limestone/90">{{ t('tours.navigationNote') }}</p>
      </header>

      <!-- Progress and the current stop. -->
      <section
        class="mt-6 rounded-[var(--sn-radius-card)] bg-white p-4 ring-1 ring-stone sm:p-6"
        aria-labelledby="progress-title"
      >
        <div class="flex flex-wrap items-center justify-between gap-2">
          <h2 id="progress-title" class="text-xl">
            {{
              state.completed
                ? t('tours.completed')
                : t('tours.stopOf', { n: state.position, total: stops.length })
            }}
          </h2>
          <span
            v-if="state.paused && !state.completed"
            class="rounded bg-ochre-light px-2 py-0.5 text-sm font-semibold text-ochre"
            >{{ t('tours.paused') }}</span
          >
        </div>
        <div
          class="mt-2 h-2 overflow-hidden rounded-full bg-limestone-deep"
          role="progressbar"
          :aria-valuemin="0"
          :aria-valuemax="stops.length"
          :aria-valuenow="state.completed ? stops.length : state.position"
          :aria-label="t('mapUi.tourProgress')"
        >
          <div
            class="h-full rounded-full bg-erenik transition-[width]"
            :style="{ width: (state.completed ? 100 : percent) + '%' }"
          />
        </div>
        <div v-if="current && !state.completed" class="mt-4">
          <p class="font-serif text-2xl font-bold">{{ current.name }}</p>
          <p v-if="current.location" class="text-walnut-soft">{{ current.location }}</p>
        </div>
        <div class="mt-4 flex flex-wrap gap-2">
          <template v-if="!state.completed">
            <AppButton variant="secondary" :disabled="state.position <= 1 || state.paused" @click="go(-1)">
              <ChevronLeft class="size-4" aria-hidden="true" />{{ t('tour.previous') }}
            </AppButton>
            <AppButton :disabled="state.position >= stops.length || state.paused" @click="go(1)">
              {{ t('tour.next') }}<ChevronRight class="size-4" aria-hidden="true" />
            </AppButton>
            <AppButton v-if="!state.paused" variant="quiet" @click="progress.pause(slug)">
              <Pause class="size-4" aria-hidden="true" />{{ t('tours.pause') }}
            </AppButton>
            <AppButton v-else variant="quiet" @click="progress.resume(slug)">
              <Play class="size-4" aria-hidden="true" />{{ t('tours.resume') }}
            </AppButton>
            <AppButton
              variant="quiet"
              :disabled="state.position < stops.length"
              @click="progress.complete(slug)"
            >
              <Check class="size-4" aria-hidden="true" />{{ t('tours.complete') }}
            </AppButton>
          </template>
          <AppButton v-else variant="secondary" @click="progress.restart(slug)">
            <RotateCcw class="size-4" aria-hidden="true" />{{ t('tours.restart') }}
          </AppButton>
        </div>
      </section>

      <!-- The official itinerary. -->
      <section class="mt-8" aria-labelledby="itinerary-title">
        <h2 id="itinerary-title" class="text-2xl">{{ t('tours.itinerary') }}</h2>
        <p v-if="walk.data.value?.distance_m" class="mt-1 text-walnut-soft" data-testid="walk-total">
          {{
            t('tours.walkTotal', {
              distance: formatDistance(walk.data.value.distance_m, locale),
              n: Math.round(walk.data.value.duration_min),
            })
          }}
          <template v-if="!walk.data.value.complete"> · {{ t('tours.walkPartial') }}</template>
        </p>
        <ol class="mt-4 space-y-3">
          <li v-for="stop in stops" :key="stop.position">
            <p
              v-if="legTo.get(stop.position)"
              class="mb-2 ml-12 text-sm text-walnut-soft"
              data-testid="walk-leg"
            >
              <template v-if="legTo.get(stop.position)!.route">{{
                t('tours.walkLeg', {
                  distance: formatDistance(legTo.get(stop.position)!.route!.distance_m, locale),
                  n: Math.max(1, Math.round(legTo.get(stop.position)!.route!.duration_min)),
                })
              }}</template>
              <template v-else>{{ t('tours.walkUnavailable') }}</template>
            </p>
            <p v-if="stop.gap_before_minutes" class="mb-2 ml-12 text-sm text-walnut-soft">
              {{ t('tours.transition', { n: stop.gap_before_minutes }) }}
            </p>
            <div
              class="flex gap-3 rounded-[var(--sn-radius-card)] border bg-white p-4"
              :class="
                stop.position === state.position && !state.completed
                  ? 'border-erenik ring-1 ring-erenik'
                  : 'border-stone'
              "
              :aria-current="stop.position === state.position && !state.completed ? 'step' : undefined"
            >
              <button
                type="button"
                class="flex size-9 shrink-0 items-center justify-center rounded-full font-bold"
                :class="
                  stop.position <= state.position ? 'bg-erenik text-white' : 'bg-limestone-deep text-erenik'
                "
                :aria-label="t('tours.goToStop', { n: stop.position, name: stop.name })"
                @click="progress.go(slug, stop.position)"
              >
                {{ stop.position }}
              </button>
              <div class="min-w-0 flex-1">
                <p class="flex flex-wrap items-center gap-2 text-sm text-walnut-soft">
                  <span v-if="stop.start_minute !== null">
                    {{ clockOffset(stop.start_minute)
                    }}<template v-if="stop.planned_minutes">
                      – {{ clockOffset(stop.start_minute + stop.planned_minutes) }} ·
                      {{ t('common.minutes', { n: stop.planned_minutes }) }}</template
                    ><template v-else> · {{ t('tours.finalVisit') }}</template>
                  </span>
                  <span v-if="stop.outside_city" class="rounded bg-limestone-deep px-2 py-0.5">{{
                    t('tours.outsideCity')
                  }}</span>
                  <DemoBadge v-if="stop.place?.is_demo" />
                </p>
                <h3 class="font-serif text-xl font-bold">{{ stop.name }}</h3>
                <p v-if="stop.location && stop.location !== stop.name" class="text-sm text-walnut-soft">
                  {{ stop.location }}
                </p>
                <p v-if="stop.highlights" class="mt-2">{{ stop.highlights }}</p>
                <p v-if="stop.pending_information" class="mt-2 rounded-md bg-ochre-light px-3 py-2 text-sm">
                  {{ t('tours.pending') }}
                </p>
                <div v-if="stop.place" class="mt-3 flex flex-wrap gap-2">
                  <AppButton variant="secondary" :to="historyLink(stop)!">
                    <Landmark class="size-4" aria-hidden="true" />{{ t('tours.history') }}
                  </AppButton>
                  <AppButton
                    variant="quiet"
                    :to="{ ...to('map'), query: { place: stop.place.slug, tour: slug } }"
                  >
                    <MapIcon class="size-4" aria-hidden="true" />{{ t('place.showOnMap') }}
                  </AppButton>
                </div>
              </div>
            </div>
          </li>
        </ol>
        <p class="mt-4 text-sm text-walnut-soft">{{ t('tours.timesNote') }}</p>
        <p v-if="walk.data.value?.legs.length" class="mt-1 text-xs text-walnut-soft">
          {{ t('tours.routeAttribution') }}
        </p>
      </section>
    </article>
  </div>
</template>
