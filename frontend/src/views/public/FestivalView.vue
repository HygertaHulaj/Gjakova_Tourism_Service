<script setup lang="ts">
/**
 * Festival page: approved overview, the published programme (filterable by timing and category), venues on a map
 * and related attractions. Sessions appear only once municipal reviewers publish them through the event workflow;
 * past editions are labelled as past and never presented as upcoming.
 */
import { ArrowLeft, CalendarDays, MapPin } from 'lucide-vue-next'
import { computed, defineAsyncComponent, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import FactCards from '@/components/heritage/FactCards.vue'
import SourceNote from '@/components/heritage/SourceNote.vue'
import ItineraryToggle from '@/components/itinerary/ItineraryToggle.vue'
import AppButton from '@/components/ui/AppButton.vue'
import DemoBadge from '@/components/ui/DemoBadge.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { useAsync } from '@/composables/useAsync'
import { useLocaleRoute } from '@/composables/useLocaleRoute'
import { eventDate, eventsApi } from '@/services/eventsApi'
import { heritageApi, type FestivalEvent, type Timing } from '@/services/heritageApi'
import type { MapMarker } from '@/types/api'

const LeafletMap = defineAsyncComponent(() => import('@/components/map/LeafletMap.vue'))
const { t } = useI18n()
const route = useRoute()
const { locale, to } = useLocaleRoute()
const series = computed(() => String(route.params.series))
const festival = useAsync(() => heritageApi.festival(locale.value, series.value))
watch([locale, series], () => void festival.run())

const timing = ref<Timing | 'all'>('all')
const category = ref('')
const events = computed(() => festival.data.value?.events ?? [])
const categories = computed(() => [...new Set(events.value.map((e) => e.category))])
const counts = computed(() => ({
  upcoming: events.value.filter((e) => e.timing === 'upcoming').length,
  ongoing: events.value.filter((e) => e.timing === 'ongoing').length,
  past: events.value.filter((e) => e.timing === 'past').length,
}))
// Default view: what a visitor can still attend; past editions remain one tap away.
watch(counts, (c) => (timing.value = c.ongoing || c.upcoming ? 'all' : c.past ? 'past' : 'all'), {
  immediate: true,
})
const shown = computed(() =>
  events.value.filter(
    (e) =>
      (timing.value === 'all' ? true : e.timing === timing.value) &&
      (!category.value || e.category === category.value),
  ),
)
const grouped = computed(() => {
  const days = new Map<string, FestivalEvent[]>()
  for (const event of shown.value) {
    const day = new Intl.DateTimeFormat(locale.value === 'sq' ? 'sq-AL' : 'en-GB', {
      dateStyle: 'full',
      timeZone: event.timezone,
    }).format(new Date(event.start_at))
    days.set(day, [...(days.get(day) ?? []), event])
  }
  return [...days.entries()]
})
const banner = computed(() => events.value.flatMap((e) => e.images)[0] ?? null)
const markers = computed<MapMarker[]>(() =>
  shown.value.map((item) => ({
    slug: item.slug,
    name: item.title,
    short_description: item.venue,
    category: { slug: item.category, name: t('events.category.' + item.category) },
    category_icon: null,
    latitude: item.latitude,
    longitude: item.longitude,
    visit_duration_minutes: 0,
    is_free: item.free,
    wheelchair_access: item.accessibility as MapMarker['wheelchair_access'],
    is_demo: item.is_demo,
    thumbnail: null,
    thumbnail_alt: '',
  })),
)
const related = computed(() => [
  ...new Map(events.value.filter((e) => e.place_slug).map((e) => [e.place_slug!, e.venue])).entries(),
])
const mapSelected = ref<string | null>(null)

function when(event: FestivalEvent) {
  return (
    eventDate(event.start_at, locale.value, event.timezone) +
    ' – ' +
    eventDate(event.end_at, locale.value, event.timezone)
  )
}
const TIMING_STYLE: Record<Timing, string> = {
  upcoming: 'bg-info-light text-info',
  ongoing: 'bg-success-light text-success',
  past: 'bg-limestone-deep text-walnut-soft',
}
</script>

<template>
  <div class="mx-auto max-w-6xl px-4 py-6 sm:px-6 sm:py-8">
    <RouterLink
      :to="to('events')"
      class="inline-flex min-h-11 items-center gap-1 text-erenik hover:underline"
    >
      <ArrowLeft class="size-4" aria-hidden="true" />{{ t('events.back') }}
    </RouterLink>
    <LoadingState v-if="festival.loading.value && !festival.data.value" />
    <section v-else-if="festival.error.value?.status === 404" class="max-w-xl py-10">
      <h1 class="text-3xl">{{ t('festival.notFound') }}</h1>
      <AppButton class="mt-6" :to="to('events')">{{ t('events.back') }}</AppButton>
    </section>
    <ErrorState
      v-else-if="festival.error.value"
      class="mt-6"
      :error="festival.error.value"
      retryable
      @retry="festival.run"
    />

    <article v-else-if="festival.data.value" class="mt-2">
      <header
        class="relative isolate overflow-hidden rounded-[var(--sn-radius-editorial)] bg-walnut text-white"
      >
        <img
          v-if="banner"
          :src="eventsApi.image(banner.id)"
          alt=""
          class="absolute inset-0 -z-20 h-full w-full object-cover"
        />
        <div v-if="banner" class="absolute inset-0 -z-10 bg-walnut/75" aria-hidden="true" />
        <div class="px-5 py-10 sm:px-10 sm:py-14">
          <p class="font-semibold tracking-wide text-ochre-light uppercase">{{ t('festival.kicker') }}</p>
          <h1 class="mt-1 max-w-3xl text-4xl sm:text-5xl">
            {{ festival.data.value.overview?.title ?? series }}
          </h1>
          <p v-if="counts.upcoming || counts.ongoing" class="mt-3 text-lg text-limestone">
            {{
              t(
                'festival.attendable',
                { n: counts.upcoming + counts.ongoing },
                counts.upcoming + counts.ongoing,
              )
            }}
          </p>
          <p v-else class="mt-3 max-w-2xl text-lg text-limestone">{{ t('festival.noUpcoming') }}</p>
        </div>
        <p v-if="banner" class="absolute end-2 bottom-2 rounded bg-walnut/85 px-2 py-1 text-xs">
          {{ t('events.photoCredit', { credit: banner.credit }) }}
        </p>
      </header>

      <section
        v-if="festival.data.value.overview"
        class="mt-10 grid gap-8 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]"
        aria-labelledby="f-about"
      >
        <div>
          <h2 id="f-about" class="text-3xl">{{ t('festival.about') }}</h2>
          <p class="mt-3 max-w-prose text-lg whitespace-pre-line">{{ festival.data.value.overview.body }}</p>
          <SourceNote
            :label="festival.data.value.overview.source_label"
            :url="festival.data.value.overview.source_url"
            :other-language="festival.data.value.overview.locale !== locale"
          />
        </div>
        <FactCards
          v-if="festival.data.value.overview.highlights.length"
          class="!grid-cols-1 self-start"
          tone="warm"
          :items="festival.data.value.overview.highlights"
          :label="t('festival.keyFacts')"
        />
      </section>

      <section class="mt-12" aria-labelledby="f-programme">
        <h2 id="f-programme" class="flex items-center gap-2 text-3xl">
          <CalendarDays class="size-7 text-erenik" aria-hidden="true" />{{ t('festival.programme') }}
        </h2>
        <p
          v-if="!events.length"
          class="mt-3 max-w-prose rounded-[var(--sn-radius-card)] border border-dashed border-stone-dark p-5 text-walnut-soft"
        >
          {{ t('festival.noProgramme') }}
        </p>
        <template v-else>
          <div class="mt-4 flex flex-wrap gap-2" role="group" :aria-label="t('festival.timingFilter')">
            <button
              v-for="key in ['all', 'ongoing', 'upcoming', 'past'] as const"
              :key="key"
              type="button"
              class="min-h-11 rounded-full border px-4"
              :class="timing === key ? 'border-erenik bg-erenik text-white' : 'border-stone-dark bg-white'"
              :aria-pressed="timing === key"
              @click="timing = key"
            >
              {{ t('festival.timing.' + key) }}<template v-if="key !== 'all'"> ({{ counts[key] }})</template>
            </button>
          </div>
          <label v-if="categories.length > 1" class="mt-3 flex max-w-xs flex-col gap-1">
            <span class="text-sm font-semibold">{{ t('events.fields.category') }}</span>
            <select v-model="category" class="interactive-field px-3">
              <option value="">{{ t('events.allCategories') }}</option>
              <option v-for="c in categories" :key="c" :value="c">{{ t('events.category.' + c) }}</option>
            </select>
          </label>
          <p v-if="!shown.length" class="mt-4 text-walnut-soft">{{ t('festival.noneForFilter') }}</p>
          <div v-for="[day, items] in grouped" :key="day" class="mt-6">
            <h3 class="font-sans text-sm font-bold tracking-wide text-walnut-soft uppercase">{{ day }}</h3>
            <ul class="mt-2 grid gap-3 md:grid-cols-2">
              <li
                v-for="event in items"
                :key="event.slug"
                class="flex flex-col rounded-[var(--sn-radius-card)] border border-stone bg-white p-4"
                :class="event.timing === 'past' ? 'opacity-90' : ''"
              >
                <p class="flex flex-wrap items-center gap-2 text-sm">
                  <span class="rounded px-2 py-0.5 font-semibold" :class="TIMING_STYLE[event.timing]">{{
                    t('festival.timing.' + event.timing)
                  }}</span>
                  <span class="text-walnut-soft">{{ t('events.category.' + event.category) }}</span>
                  <DemoBadge v-if="event.is_demo" />
                </p>
                <RouterLink
                  :to="to('event', { slug: event.slug })"
                  class="mt-2 font-serif text-xl font-bold text-erenik hover:underline"
                >
                  {{ event.title }}
                </RouterLink>
                <p class="mt-1 text-walnut-soft">{{ event.summary }}</p>
                <p class="mt-2 text-sm">
                  <time :datetime="event.start_at">{{ when(event) }}</time>
                </p>
                <p class="mt-1 flex items-start gap-1 text-sm">
                  <MapPin class="mt-0.5 size-4 shrink-0 text-erenik" aria-hidden="true" />
                  <RouterLink
                    v-if="event.place_slug"
                    :to="to('place', { slug: event.place_slug })"
                    class="underline"
                    >{{ event.venue }}</RouterLink
                  >
                  <template v-else>{{ event.venue }}</template>
                </p>
                <div class="mt-auto flex flex-wrap gap-2 pt-3">
                  <ItineraryToggle
                    v-if="event.timing !== 'past'"
                    :stop="{ kind: 'event', slug: event.slug, name: event.title }"
                  />
                  <AppButton variant="quiet" :to="to('event', { slug: event.slug })">{{
                    t('events.details')
                  }}</AppButton>
                </div>
              </li>
            </ul>
          </div>
        </template>
      </section>

      <section v-if="markers.length" class="mt-12" aria-labelledby="f-map">
        <h2 id="f-map" class="text-3xl">{{ t('festival.venues') }}</h2>
        <div class="relative mt-4 h-80 overflow-hidden rounded-[var(--sn-radius-card)] ring-1 ring-stone">
          <LeafletMap
            :markers="markers"
            :selected="mapSelected"
            :user="null"
            :label="t('festival.venues')"
            :you-are-here="t('map.youAreHere')"
            @select="(slug: string) => (mapSelected = slug)"
          />
        </div>
        <AppButton class="mt-3" variant="secondary" :to="{ ...to('map'), query: { view: 'city' } }">{{
          t('festival.openCityMap')
        }}</AppButton>
      </section>

      <section v-if="related.length" class="mt-12" aria-labelledby="f-related">
        <h2 id="f-related" class="text-3xl">{{ t('festival.related') }}</h2>
        <ul class="mt-3 flex flex-wrap gap-2">
          <li v-for="[slug, venue] in related" :key="slug">
            <AppButton variant="secondary" :to="to('place', { slug })">{{ venue }}</AppButton>
          </li>
        </ul>
      </section>
    </article>
  </div>
</template>
