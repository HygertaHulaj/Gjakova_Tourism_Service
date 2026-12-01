<script setup lang="ts">
/**
 * "Plan a visit": the visitor says how much time they have and what interests them; the server returns a route
 * built only from verified data (opening hours on that day, visit durations, walking times). No AI decides anything.
 * Optionally (when AI is available) the visitor can ask for the walk to be described in words; the server checks that
 * text against the plan (ADR-42) and the plan itself never changes.
 * The form lives in the URL so a plan can be shared; the visitor's location never does.
 */
import {
  Accessibility,
  CalendarDays,
  Clock,
  Footprints,
  Hourglass,
  Info,
  MapPin,
  Sparkles,
} from 'lucide-vue-next'
import { computed, nextTick, onMounted, reactive, ref, shallowRef, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import AppButton from '@/components/ui/AppButton.vue'
import DemoBadge from '@/components/ui/DemoBadge.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { useAsync } from '@/composables/useAsync'
import { useLocaleRoute } from '@/composables/useLocaleRoute'
import { useItinerary } from '@/composables/useItinerary'
import { eventCategories } from '@/services/eventsApi'
import { toApiError, type ApiError } from '@/services/http'
import { publicApi } from '@/services/publicApi'
import type {
  EventPlanStop,
  PlanNarrative,
  PlanNarrativeOut,
  PlanOut,
  PlanRequest,
  PlanStop,
} from '@/types/api'
import {
  clock,
  durationParts,
  formFromQuery,
  localInstants,
  MINUTE_OPTIONS,
  PACES,
  PLAN_TIMEZONE,
  queryFromForm,
  toRequest,
  type PlanForm,
  zoneOffsetMinutes,
} from '@/utils/plan'

const { t, locale } = useI18n()
const route = useRoute()
const router = useRouter()
const { locale: lang, to } = useLocaleRoute()

const form = reactive<PlanForm>(formFromQuery(route.query))
// Stops saved with "Add to itinerary" are passed to the same planner as preferred stops.
const itinerary = useItinerary()
const useSaved = ref(true)
function withSaved(request: PlanRequest): PlanRequest {
  if (!useSaved.value || !itinerary.stops.value.length) return request
  const events = itinerary.events.value
  return {
    ...request,
    places: itinerary.places.value,
    ...(events.length
      ? { include_events: true, event_categories: request.event_categories ?? [], events }
      : {}),
  }
}
const categories = useAsync(() => publicApi.categories(lang.value))
const places = useAsync(() => publicApi.map(lang.value))
watch(lang, () => {
  void categories.run()
  void places.run()
  if (result.value) void submit()
})

const result = shallowRef<PlanOut | null>(null)
const preferences = ref<HTMLElement | null>(null)
const resultsHeading = ref<HTMLElement | null>(null)
const lastRequest = shallowRef<PlanRequest | null>(null) // kept in memory only (may hold the visitor's location)
const features = useAsync(() => publicApi.features())
const narrative = shallowRef<PlanNarrative | null>(null)
const narrativeNotice = ref<PlanNarrativeOut['notice'] | 'failed' | null>(null)
const describing = ref(false)
const stopTexts = computed(() => new Map(narrative.value?.stops.map((s) => [s.slug, s.text]) ?? []))
const loading = ref(false)
const error = ref<ApiError | null>(null)
const locationError = ref(false)
const repeatedStart = computed(() => form.when === 'later' && localInstants(form.at).length > 1)
const showNoEvents = computed(
  () =>
    result.value?.include_events &&
    !result.value.stops.some((stop) => stop.type === 'event') &&
    !result.value.excluded.some((item) => item.type === 'event'),
)

function locate(): Promise<{ latitude: number; longitude: number } | null> {
  return new Promise((resolve) => {
    if (!('geolocation' in navigator)) return resolve(null)
    navigator.geolocation.getCurrentPosition(
      (p) => resolve({ latitude: p.coords.latitude, longitude: p.coords.longitude }),
      () => resolve(null),
      { enableHighAccuracy: true, timeout: 10_000, maximumAge: 60_000 },
    )
  })
}

async function submit(focusResults = false) {
  if (loading.value) return
  loading.value = true
  error.value = null
  locationError.value = false
  void router.replace({ query: queryFromForm(form) })
  try {
    const location = form.start === 'location' ? await locate() : null
    if (form.start === 'location' && !location) locationError.value = true // plan from the centre instead
    narrative.value = null
    narrativeNotice.value = null
    lastRequest.value = withSaved(toRequest(form, location))
    result.value = await publicApi.plan(lang.value, lastRequest.value)
    if (focusResults) {
      await nextTick()
      resultsHeading.value?.focus()
    }
  } catch (caught) {
    error.value = toApiError(caught)
    result.value = null
  } finally {
    loading.value = false
  }
}

function editPreferences() {
  preferences.value?.focus()
}

/** Ask the AI to describe the plan on screen. The same start time is sent so the server recomputes the same plan. */
async function describe() {
  if (!result.value || !lastRequest.value || result.value.include_events) return
  describing.value = true
  narrativeNotice.value = null
  try {
    const shown = result.value
    const response = await publicApi.planNarrative(lang.value, {
      ...lastRequest.value,
      start_at: shown.start_at,
    })
    if (result.value !== shown) return
    const sameStops = response.plan.stops.map(stopKey).join() === shown.stops.map(stopKey).join()
    if (response.narrative && sameStops) narrative.value = response.narrative
    else narrativeNotice.value = response.notice ?? 'unverified'
  } catch {
    narrativeNotice.value = 'failed'
  } finally {
    describing.value = false
  }
}

// A shared link (with settings in the URL) shows its plan straight away.
onMounted(() => {
  if (route.query.minutes) void submit()
})

function toggleCategory(slug: string) {
  form.categories = form.categories.includes(slug)
    ? form.categories.filter((c) => c !== slug)
    : [...form.categories, slug]
}

const tz = computed(() => result.value?.assumptions.timezone ?? 'Europe/Belgrade')
const crossesOffset = computed(
  () =>
    !!result.value &&
    zoneOffsetMinutes(new Date(result.value.start_at), tz.value) !==
      zoneOffsetMinutes(new Date(result.value.end_at), tz.value),
)
const time = (iso: string) => clock(iso, locale.value, tz.value, crossesOffset.value)
const stopKey = (stop: PlanStop) =>
  stop.type === 'event' ? stop.id : (stop.id ?? 'place:' + stop.place.slug)
function eventTime(iso: string, event: EventPlanStop['event']) {
  return new Intl.DateTimeFormat(lang.value, {
    timeZone: event.timezone,
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: new Date(iso).getUTCSeconds() ? '2-digit' : undefined,
    hourCycle: 'h23',
    timeZoneName: 'shortOffset',
  }).format(new Date(iso))
}
function duration(minutes: number): string {
  const totalSeconds = Math.round(minutes * 60)
  const { hours, minutes: rest } = durationParts(Math.floor(totalSeconds / 60))
  const seconds = totalSeconds % 60
  if (!hours && seconds && !rest) return t('plan.seconds', { n: seconds })
  if (!hours && seconds) return t('plan.minutesSeconds', { m: rest, s: seconds })
  if (!hours) return t('plan.minutes', { n: rest })
  return rest ? t('plan.hoursMinutes', { h: hours, m: rest }) : t('plan.hours', { n: hours }, hours)
}

const minDate = computed(() => {
  const now = new Date()
  const local = new Date(now.getTime() + zoneOffsetMinutes(now, PLAN_TIMEZONE) * 60_000)
  return local.toISOString().slice(0, 16)
})
const fieldset = 'space-y-2'
const legend = 'mb-2 font-medium'
const chip =
  'flex min-h-11 cursor-pointer items-center rounded-full border px-4 has-[:checked]:border-erenik has-[:checked]:bg-erenik has-[:checked]:text-limestone has-[:focus-visible]:outline has-[:focus-visible]:outline-3 has-[:focus-visible]:outline-ochre'
</script>

<template>
  <div class="mx-auto max-w-6xl px-4 py-8 sm:px-6 sm:py-12">
    <h1 class="text-3xl sm:text-4xl">{{ t('plan.title') }}</h1>
    <p class="mt-2 max-w-2xl text-lg text-walnut-soft">{{ t('plan.lead') }}</p>

    <div class="mt-8 grid gap-10 lg:grid-cols-[22rem_minmax(0,1fr)]">
      <form class="space-y-6" @submit.prevent="submit(true)">
        <h2 ref="preferences" tabindex="-1" class="scroll-mt-4 text-xl">{{ t('ux.planPreferences') }}</h2>
        <fieldset v-if="itinerary.stops.value.length" :class="fieldset">
          <legend :class="legend">{{ t('itinerary.title', { n: itinerary.stops.value.length }) }}</legend>
          <ul class="space-y-1">
            <li
              v-for="stop in itinerary.stops.value"
              :key="stop.kind + stop.slug"
              class="flex items-center justify-between gap-2"
            >
              <span class="min-w-0">
                <span class="block truncate font-medium">{{ stop.name }}</span>
                <span class="text-xs text-walnut-soft">{{ t('itinerary.kind.' + stop.kind) }}</span>
              </span>
              <button
                type="button"
                class="min-h-11 shrink-0 px-2 text-sm text-erenik underline"
                :aria-label="t('itinerary.removeNamed', { name: stop.name })"
                @click="itinerary.remove(stop.kind, stop.slug)"
              >
                {{ t('itinerary.remove') }}
              </button>
            </li>
          </ul>
          <label class="mt-2 flex min-h-11 items-center gap-2">
            <input v-model="useSaved" type="checkbox" class="size-5 accent-erenik" />
            {{ t('itinerary.useInPlan') }}
          </label>
          <p class="text-sm text-walnut-soft">{{ t('itinerary.planNote') }}</p>
        </fieldset>
        <fieldset :class="fieldset">
          <legend :class="legend">{{ t('plan.timeLabel') }}</legend>
          <div class="flex flex-wrap gap-2">
            <label v-for="m in MINUTE_OPTIONS" :key="m" :class="chip" class="border-stone-dark bg-white">
              <input v-model.number="form.minutes" type="radio" name="minutes" :value="m" class="sr-only" />
              {{ duration(m) }}
            </label>
          </div>
        </fieldset>

        <fieldset :class="fieldset">
          <legend :class="legend">{{ t('plan.interestsLabel') }}</legend>
          <p class="text-sm text-walnut-soft">{{ t('plan.interestsHint') }}</p>
          <div class="flex flex-wrap gap-2">
            <label
              v-for="c in (categories.data.value ?? []).filter((c) => c.place_count > 0)"
              :key="c.slug"
              :class="chip"
              class="border-stone-dark bg-white"
            >
              <input
                type="checkbox"
                class="sr-only"
                :checked="form.categories.includes(c.slug)"
                @change="toggleCategory(c.slug)"
              />
              {{ c.name }}
            </label>
          </div>
        </fieldset>

        <fieldset :class="fieldset">
          <legend :class="legend">{{ t('plan.eventOptions') }}</legend>
          <label class="flex min-h-11 items-center gap-2">
            <input v-model="form.includeEvents" type="checkbox" class="size-5 accent-erenik" />
            {{ t('plan.includeEvents') }}
          </label>
          <div
            v-if="form.includeEvents"
            class="space-y-2"
            role="group"
            :aria-label="t('plan.eventInterests')"
          >
            <p class="text-sm text-walnut-soft">{{ t('plan.eventInterestsHint') }}</p>
            <div class="flex flex-wrap gap-2">
              <label
                v-for="category in eventCategories"
                :key="category"
                :class="chip"
                class="border-stone-dark bg-white"
              >
                <input v-model="form.eventCategories" type="checkbox" :value="category" class="sr-only" />
                {{ t('events.category.' + category) }}
              </label>
            </div>
          </div>
        </fieldset>

        <fieldset :class="fieldset">
          <legend :class="legend">{{ t('plan.startLabel') }}</legend>
          <label class="flex min-h-11 items-center gap-2">
            <input v-model="form.start" type="radio" value="centre" class="size-5 accent-erenik" />
            {{ t('plan.startCentre') }}
          </label>
          <label class="flex min-h-11 items-center gap-2">
            <input v-model="form.start" type="radio" value="location" class="size-5 accent-erenik" />
            {{ t('plan.startLocation') }}
          </label>
          <label class="flex min-h-11 items-center gap-2">
            <input v-model="form.start" type="radio" value="place" class="size-5 accent-erenik" />
            {{ t('plan.startPlace') }}
          </label>
          <select
            v-if="form.start === 'place'"
            v-model="form.startPlace"
            :aria-label="t('plan.startPlace')"
            class="min-h-11 w-full rounded-md border border-stone-dark bg-white px-3"
          >
            <option value="" disabled>{{ t('plan.choosePlace') }}</option>
            <option v-for="p in places.data.value ?? []" :key="p.slug" :value="p.slug">{{ p.name }}</option>
          </select>
          <p v-if="form.start === 'location'" class="text-sm text-walnut-soft">
            {{ t('map.locationPrivacy') }}
          </p>
        </fieldset>

        <fieldset :class="fieldset">
          <legend :class="legend">{{ t('plan.whenLabel') }}</legend>
          <label class="flex min-h-11 items-center gap-2">
            <input v-model="form.when" type="radio" value="now" class="size-5 accent-erenik" />
            {{ t('plan.now') }}
          </label>
          <label class="flex min-h-11 items-center gap-2">
            <input v-model="form.when" type="radio" value="later" class="size-5 accent-erenik" />
            {{ t('plan.later') }}
          </label>
          <input
            v-if="form.when === 'later'"
            v-model="form.at"
            type="datetime-local"
            required
            :min="minDate"
            :aria-label="t('plan.later')"
            class="min-h-11 w-full rounded-md border border-stone-dark bg-white px-3"
            @input="form.offset = ''"
          />
          <p v-if="form.when === 'later'" class="text-sm text-walnut-soft">{{ t('plan.municipalTime') }}</p>
          <label v-if="repeatedStart" class="grid gap-1">
            {{ t('plan.repeatedStart') }}
            <select
              v-model="form.offset"
              required
              class="min-h-11 rounded-md border border-stone-dark bg-white px-3"
            >
              <option value="" disabled>{{ t('plan.chooseOccurrence') }}</option>
              <option value="earlier">{{ t('plan.firstOccurrence') }}</option>
              <option value="later">{{ t('plan.secondOccurrence') }}</option>
            </select>
          </label>
        </fieldset>

        <fieldset :class="fieldset">
          <legend :class="legend">{{ t('plan.paceLabel') }}</legend>
          <div class="flex flex-wrap gap-2">
            <label v-for="p in PACES" :key="p" :class="chip" class="border-stone-dark bg-white">
              <input v-model="form.pace" type="radio" name="pace" :value="p" class="sr-only" />
              {{ t(`plan.pace.${p}`) }}
            </label>
          </div>
        </fieldset>

        <label class="flex min-h-11 items-center gap-2">
          <input v-model="form.wheelchair" type="checkbox" class="size-5 accent-erenik" />
          <Accessibility class="size-5 text-erenik" aria-hidden="true" />
          {{ t('plan.wheelchair') }}
        </label>

        <AppButton type="submit" block :loading="loading">{{ t('plan.submit') }}</AppButton>
      </form>

      <section aria-live="polite" :aria-busy="loading" :aria-label="t('plan.resultLabel')" class="min-w-0">
        <ErrorState v-if="error" :error="error" />
        <LoadingState v-else-if="loading && !result" :label="t('plan.planning')" />
        <p v-else-if="!result" class="rounded-lg border border-dashed border-stone-dark p-6 text-walnut-soft">
          {{ t('plan.empty') }}
        </p>

        <template v-else>
          <p v-if="locationError" role="alert" class="mb-4 rounded-md bg-ochre-light px-4 py-3">
            {{ t('plan.locationFallback') }}
          </p>
          <p v-if="showNoEvents" class="mb-4 rounded-md bg-white px-4 py-3 ring-1 ring-stone">
            {{ t('plan.noEvents') }}
          </p>

          <div v-if="!result.stops.length" class="rounded-lg bg-white p-6 ring-1 ring-stone">
            <h2 ref="resultsHeading" tabindex="-1" class="text-2xl">{{ t('plan.noStopsTitle') }}</h2>
            <p class="mt-2 text-walnut-soft">{{ t('plan.noStopsText') }}</p>
          </div>

          <template v-else>
            <h2 ref="resultsHeading" tabindex="-1" class="text-2xl">
              {{
                t(
                  'plan.summary',
                  { n: result.stops.length, duration: duration(result.used_minutes) },
                  result.stops.length,
                )
              }}
            </h2>
            <p class="mt-1 text-walnut-soft">
              {{ t('plan.timeframe', { start: time(result.start_at), end: time(result.end_at) }) }}
              <template v-if="result.unused_minutes >= 15">
                {{ t('plan.spare', { duration: duration(result.unused_minutes) }) }}
              </template>
            </p>

            <div v-if="features.data.value?.ai && !result.include_events && !narrative" class="mt-4">
              <AppButton variant="secondary" :loading="describing" @click="describe">
                <Sparkles class="size-4" aria-hidden="true" />{{ t('plan.describe') }}
              </AppButton>
              <p v-if="narrativeNotice" role="status" class="mt-2 text-sm text-walnut-soft">
                {{ t(`plan.narrativeNotice.${narrativeNotice}`) }}
              </p>
            </div>
            <div v-if="narrative" class="mt-4 rounded-lg bg-white p-4 ring-1 ring-stone">
              <p class="text-lg leading-relaxed">{{ narrative.intro }}</p>
              <p class="mt-2 flex items-center gap-1 text-sm text-walnut-soft">
                <Sparkles class="size-4 shrink-0" aria-hidden="true" />{{ t('plan.narrativeNote') }}
              </p>
            </div>

            <ol class="mt-6 space-y-0">
              <li v-for="stop in result.stops" :key="stopKey(stop)" class="relative pb-6 pl-12 last:pb-0">
                <span
                  class="absolute top-0 left-0 flex size-9 items-center justify-center rounded-full bg-erenik font-serif text-lg font-bold text-limestone"
                  aria-hidden="true"
                >
                  {{ stop.order }}
                </span>
                <span class="absolute top-9 bottom-0 left-[1.0625rem] w-0.5 bg-stone" aria-hidden="true" />

                <p class="flex flex-wrap items-center gap-x-2 text-sm text-walnut-soft">
                  <Footprints class="size-4 text-erenik" aria-hidden="true" />
                  <template v-if="stop.travel.meters === 0">{{ t('plan.alreadyThere') }}</template>
                  <template v-else-if="stop.travel.estimated">
                    {{
                      t('plan.walkEstimated', {
                        min: stop.travel.minutes,
                        m: Math.round(stop.travel.meters / 10) * 10,
                      })
                    }}
                  </template>
                  <template v-else-if="stop.travel.routed">{{
                    t('plan.walkRouted', {
                      min: stop.travel.minutes,
                      m: Math.round(stop.travel.meters / 10) * 10,
                    })
                  }}</template>
                  <template v-else>{{
                    t('plan.walkVerified', { min: stop.travel.minutes, m: stop.travel.meters })
                  }}</template>
                </p>
                <p v-if="stop.wait_minutes > 0" class="mt-1 flex items-center gap-2 text-sm">
                  <Hourglass class="size-4 text-ochre" aria-hidden="true" />
                  {{
                    t(stop.type === 'event' ? 'plan.waitForEvent' : 'plan.wait', {
                      time: time(stop.visit_start_at),
                      duration: duration(stop.wait_minutes),
                    })
                  }}
                </p>

                <div
                  v-if="stop.type === 'event'"
                  class="mt-2 rounded-lg border-l-4 border-erenik bg-white p-3 ring-1 ring-stone"
                >
                  <p class="inline-flex items-center gap-2 text-sm font-medium text-erenik">
                    <CalendarDays class="size-4" aria-hidden="true" />
                    {{ t('plan.eventStop') }} · {{ t('events.category.' + stop.event.category) }}
                  </p>
                  <p class="mt-1 font-medium tabular-nums">
                    <span class="sr-only">{{ t('plan.stopLabel', { n: stop.order }) }}</span>
                    {{ time(stop.visit_start_at) }}–{{ time(stop.depart_at) }}
                  </p>
                  <h3 class="text-lg">
                    <RouterLink :to="stop.event.detail_url" class="text-erenik underline">{{
                      stop.event.title
                    }}</RouterLink>
                  </h3>
                  <p>{{ stop.event.venue }}</p>
                  <p class="text-sm text-walnut-soft">
                    {{
                      t(stop.event.attendance === 'fixed' ? 'plan.eventStarts' : 'plan.eventAttendance', {
                        time: eventTime(stop.event.start_at, stop.event),
                        duration: duration(stop.visit_minutes),
                      })
                    }}
                  </p>
                  <DemoBadge v-if="stop.event.is_demo" />
                </div>
                <div v-else class="mt-2 flex gap-3 rounded-lg bg-white p-3 ring-1 ring-stone">
                  <img
                    v-if="stop.place.thumbnail"
                    :src="stop.place.thumbnail"
                    alt=""
                    class="size-16 shrink-0 rounded-md object-cover"
                  />
                  <div class="min-w-0">
                    <p class="font-medium tabular-nums">
                      <span class="sr-only">{{ t('plan.stopLabel', { n: stop.order }) }}</span>
                      {{ time(stop.visit_start_at) }}–{{ time(stop.depart_at) }}
                    </p>
                    <h3 class="text-lg">
                      <RouterLink
                        :to="to('place', { slug: stop.place.slug })"
                        class="text-erenik hover:underline"
                      >
                        {{ stop.place.name }}
                      </RouterLink>
                    </h3>
                    <p class="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-walnut-soft">
                      {{ stop.place.category }}
                      <DemoBadge v-if="stop.place.is_demo" />
                      <span class="inline-flex items-center gap-1">
                        <Clock class="size-4" aria-hidden="true" />{{
                          t('plan.visitFor', { duration: duration(stop.visit_minutes) })
                        }}
                      </span>
                      <span v-if="clock(stop.closes_at, locale, tz) !== '00:00'">{{
                        t('plan.closesAt', { time: time(stop.closes_at) })
                      }}</span>
                    </p>
                    <p v-if="stopTexts.get(stop.place.slug)" class="mt-2">
                      {{ stopTexts.get(stop.place.slug) }}
                    </p>
                    <RouterLink
                      :to="{ ...to('map'), query: { place: stop.place.slug } }"
                      class="mt-1 inline-flex min-h-11 items-center gap-1 text-sm text-erenik underline"
                    >
                      <MapPin class="size-4" aria-hidden="true" />{{ t('place.showOnMap') }}
                    </RouterLink>
                  </div>
                </div>
              </li>
            </ol>
            <p v-if="narrative" class="mt-4 pl-12 text-walnut-soft">{{ narrative.closing }}</p>
          </template>

          <div class="mt-6 flex flex-wrap gap-2">
            <AppButton
              v-if="result.stops.length"
              variant="secondary"
              :disabled="loading"
              @click="submit(true)"
              >{{ t('ux.tryAgain') }}</AppButton
            >
            <AppButton variant="quiet" @click="editPreferences">{{ t('ux.editPreferences') }}</AppButton>
          </div>

          <section v-if="result.excluded.length" class="mt-10" aria-labelledby="excluded-title">
            <h2 id="excluded-title" class="text-xl">{{ t('plan.excludedTitle') }}</h2>
            <ul class="mt-3 divide-y divide-stone border-y border-stone">
              <li
                v-for="item in result.excluded"
                :key="item.type === 'event' ? item.id : 'place:' + item.slug"
                class="flex flex-wrap justify-between gap-x-4 py-2"
              >
                <RouterLink
                  :to="to(item.type === 'event' ? 'event' : 'place', { slug: item.slug })"
                  class="text-erenik hover:underline"
                  >{{ item.name }}</RouterLink
                >
                <span class="text-sm text-walnut-soft">{{
                  t(`plan.${item.type === 'event' ? 'eventReason' : 'reason'}.${item.reason}`)
                }}</span>
              </li>
            </ul>
          </section>

          <ul
            v-if="result.warnings.some((w) => w !== 'no_stops')"
            class="mt-8 space-y-2 text-sm text-walnut-soft"
          >
            <li v-for="w in result.warnings.filter((w) => w !== 'no_stops')" :key="w" class="flex gap-2">
              <Info class="mt-0.5 size-4 shrink-0" aria-hidden="true" />{{ t(`plan.warning.${w}`) }}
            </li>
          </ul>
        </template>
      </section>
    </div>
  </div>
</template>
