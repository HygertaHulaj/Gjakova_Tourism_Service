<script setup lang="ts">
/**
 * Physical walking navigation for an official tour: from the visitor's real position to the current stop, along
 * mapped pedestrian ways, with the next manoeuvre, distance left, re-routing when they leave the route and arrival.
 * Location is requested only when the visitor presses start, is kept in memory on this device and never stored.
 * The virtual tour (map, no location) is a separate mode; this page links to it but never mixes the two.
 */
import { ArrowLeft, Footprints, LocateFixed, Map as MapIcon, Navigation, Square } from 'lucide-vue-next'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import LeafletMap from '@/components/map/LeafletMap.vue'
import AppButton from '@/components/ui/AppButton.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { useAsync } from '@/composables/useAsync'
import { useLocaleRoute } from '@/composables/useLocaleRoute'
import { useTourProgress } from '@/composables/useTourProgress'
import { useWalkingNavigation } from '@/composables/useWalkingNavigation'
import { formatDistance, type RouteInstruction } from '@/services/routesApi'
import { toursApi, type PublicStop } from '@/services/toursApi'
import type { MapMarker } from '@/types/api'

const { t } = useI18n()
const route = useRoute()
const { locale, to } = useLocaleRoute()
const progress = useTourProgress()
const nav = useWalkingNavigation()
const slug = computed(() => String(route.params.slug))
const tour = useAsync(() => toursApi.get(locale.value, slug.value))
watch([locale, slug], () => void tour.run())
const accessible = ref(false)

const stops = computed(() => tour.data.value?.stop_list ?? [])
const state = computed(() => progress.get(slug.value))
/** The current stop if it has a verified place, otherwise the next one that has. */
const target = computed<PublicStop | undefined>(() => {
  const from = state.value.position || 1
  return stops.value.find((s) => s.place && s.position >= from) ?? undefined
})
const nextTarget = computed(() =>
  target.value ? stops.value.find((s) => s.place && s.position > target.value!.position) : undefined,
)
const markers = computed<MapMarker[]>(() => {
  const place = target.value?.place
  if (!place) return []
  return [
    {
      kind: 'attraction',
      slug: place.slug,
      name: place.name,
      short_description: place.short_description,
      category: { slug: '', name: '' },
      category_icon: null,
      latitude: place.latitude,
      longitude: place.longitude,
      visit_duration_minutes: 0,
      is_free: false,
      wheelchair_access: 'unknown',
      is_demo: place.is_demo,
      thumbnail: null,
      thumbnail_alt: '',
    } as MapMarker,
  ]
})
const user = computed(() =>
  nav.position.value ? { latitude: nav.position.value[0], longitude: nav.position.value[1] } : null,
)
const paths = computed(() => (nav.route.value ? [nav.route.value.geometry] : []))
const active = computed(() => nav.status.value !== 'idle')
const hasSteps = computed(() => nav.route.value?.segments.some((s) => s.steps) ?? false)

function begin() {
  const place = target.value?.place
  if (!place) return
  if (!state.value.started) progress.start(slug.value)
  progress.go(slug.value, target.value!.position)
  nav.start([place.latitude, place.longitude], { accessible: accessible.value })
}
function continueToNext() {
  const next = nextTarget.value
  if (!next?.place) {
    progress.complete(slug.value)
    nav.stop()
    return
  }
  progress.go(slug.value, next.position)
  nav.start([next.place.latitude, next.place.longitude], { accessible: accessible.value })
}
watch(accessible, () => {
  if (active.value && nav.status.value !== 'arrived') begin()
})

function instructionText(step: RouteInstruction | null): string {
  if (!step) return ''
  const dir = step.modifier ? t(`navigate.dir.${step.modifier}`) : ''
  const street = step.street ?? ''
  switch (step.type) {
    case 'arrive':
      return t('navigate.instruction.arrive', { name: target.value?.name ?? '' })
    case 'turn':
      return street
        ? t('navigate.instruction.turn', { dir, street })
        : t('navigate.instruction.turnUnnamed', { dir })
    case 'continue':
      return street
        ? t('navigate.instruction.continue', { street })
        : t('navigate.instruction.continueUnnamed')
    default:
      return street ? t('navigate.instruction.depart', { street }) : t('navigate.instruction.departUnnamed')
  }
}
const firstInstruction = computed(() => nav.route.value?.instructions[0] ?? null)
const minutesLeft = computed(() => {
  const p = nav.progress.value
  const r = nav.route.value
  if (!p || !r || !r.distance_m) return 0
  return Math.max(1, Math.round((r.duration_min * p.remaining) / r.distance_m))
})
</script>

<template>
  <div class="mx-auto max-w-5xl px-4 py-6 sm:px-6 sm:py-8">
    <RouterLink
      :to="to('tour', { slug })"
      class="inline-flex min-h-11 items-center gap-1 text-erenik hover:underline"
    >
      <ArrowLeft class="size-4" aria-hidden="true" />{{ tour.data.value?.title ?? t('tours.all') }}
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
      <header>
        <p class="font-semibold tracking-wide text-erenik uppercase">{{ t('navigate.title') }}</p>
        <h1 class="mt-1 text-3xl">
          {{ target ? t('navigate.to', { n: target.position, name: target.name }) : tour.data.value.title }}
        </h1>
        <p class="mt-2 max-w-2xl text-walnut-soft">{{ t('navigate.lead') }}</p>
      </header>

      <p v-if="!target" class="mt-6 rounded-md bg-ochre-light px-4 py-3">{{ t('navigate.noStop') }}</p>

      <template v-else>
        <!-- Current instruction (announced politely to screen readers as it changes). -->
        <section
          class="mt-5 rounded-[var(--sn-radius-card)] bg-walnut p-5 text-white"
          aria-live="polite"
          data-testid="nav-panel"
        >
          <template v-if="nav.status.value === 'idle'">
            <p class="text-lg">{{ t('tours.navigationNote') }}</p>
            <label class="mt-4 flex min-h-11 items-center gap-2">
              <input v-model="accessible" type="checkbox" class="size-5" />
              <span>{{ t('navigate.accessible') }}</span>
            </label>
            <p class="text-sm text-limestone">{{ t('navigate.accessibleNote') }}</p>
            <div class="mt-4 flex flex-wrap gap-2">
              <AppButton @click="begin">
                <LocateFixed class="size-4" aria-hidden="true" />{{ t('navigate.useLocation') }}
              </AppButton>
            </div>
          </template>
          <p v-else-if="nav.status.value === 'locating'" class="text-lg">{{ t('navigate.locating') }}</p>
          <p v-else-if="nav.status.value === 'routing'" class="text-lg">{{ t('navigate.routing') }}</p>
          <p v-else-if="nav.status.value === 'recalculating'" class="text-lg">
            {{ t('navigate.recalculating') }}
          </p>
          <p v-else-if="nav.status.value === 'error'" class="text-lg" role="alert">
            {{ t(`navigate.${nav.error.value ?? 'routeError'}`) }}
          </p>
          <template v-else-if="nav.status.value === 'arrived'">
            <p class="font-serif text-2xl font-bold">{{ t('navigate.arrived', { name: target.name }) }}</p>
            <p class="mt-1 text-limestone">
              {{ nextTarget ? t('navigate.arrivedLead') : t('navigate.finished') }}
            </p>
            <div class="mt-4 flex flex-wrap gap-2">
              <AppButton v-if="nextTarget" @click="continueToNext">
                <Navigation class="size-4" aria-hidden="true" />{{
                  t('navigate.nextStop', { n: nextTarget.position })
                }}
              </AppButton>
              <AppButton v-else @click="continueToNext">{{ t('tours.complete') }}</AppButton>
              <AppButton
                variant="secondary"
                :to="
                  target.place!.has_heritage
                    ? to('heritage', { slug: target.place!.slug })
                    : to('place', { slug: target.place!.slug })
                "
                >{{ t('navigate.openStop') }}</AppButton
              >
            </div>
          </template>
          <template v-else-if="nav.progress.value">
            <p class="text-sm text-limestone">
              {{
                t('navigate.inDistance', {
                  distance: formatDistance(nav.progress.value.distanceToNext, locale),
                })
              }}
            </p>
            <p class="font-serif text-2xl font-bold" data-testid="nav-instruction">
              {{ instructionText(nav.progress.value.next ?? firstInstruction) }}
            </p>
            <p class="mt-2">
              {{
                t('navigate.remaining', {
                  distance: formatDistance(nav.progress.value.remaining, locale),
                  n: minutesLeft,
                })
              }}
            </p>
            <p v-if="hasSteps" class="mt-1 text-sm text-ochre-light">{{ t('navigate.steps') }}</p>
          </template>
          <p
            v-if="nav.accuracy.value !== null && nav.accuracy.value > 50 && active"
            class="mt-2 text-sm text-ochre-light"
          >
            {{ t('navigate.poorAccuracy', { n: nav.accuracy.value }) }}
          </p>
          <div v-if="active && nav.status.value !== 'arrived'" class="mt-4 flex flex-wrap gap-2">
            <AppButton variant="secondary" @click="nav.stop()">
              <Square class="size-4" aria-hidden="true" />{{ t('navigate.stop') }}
            </AppButton>
            <label class="flex min-h-11 items-center gap-2 text-sm">
              <input v-model="accessible" type="checkbox" class="size-5" />
              <span>{{ t('navigate.accessible') }}</span>
            </label>
          </div>
        </section>

        <div
          class="relative mt-4 h-[50vh] min-h-72 overflow-hidden rounded-[var(--sn-radius-card)] ring-1 ring-stone"
        >
          <LeafletMap
            :markers="markers"
            :selected="target.place!.slug"
            :user="user"
            :paths="paths"
            fit-paths
            :label="t('navigate.title')"
            :you-are-here="t('map.youAreHere')"
          />
        </div>
        <p class="mt-2 flex items-start gap-1 text-sm text-walnut-soft">
          <Footprints class="mt-0.5 size-4 shrink-0" aria-hidden="true" />{{ t('navigate.safety') }}
        </p>
        <p v-if="nav.accuracy.value !== null" class="text-xs text-walnut-soft">
          {{ t('navigate.accuracy', { n: nav.accuracy.value }) }} · {{ t('tours.routeAttribution') }}
        </p>
        <p class="mt-4">
          {{ t('navigate.virtualInstead') }}
          <RouterLink
            :to="{ ...to('map'), query: { tour: slug, place: target.place!.slug } }"
            class="inline-flex min-h-11 items-center gap-1 font-semibold text-erenik hover:underline"
          >
            <MapIcon class="size-4" aria-hidden="true" />{{ t('tours.startVirtual') }}
          </RouterLink>
        </p>
      </template>
    </article>
  </div>
</template>
