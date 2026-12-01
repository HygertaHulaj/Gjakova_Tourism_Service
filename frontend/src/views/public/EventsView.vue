<script setup lang="ts">
import { computed, defineAsyncComponent, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import EditorialHeader from '@/components/layout/EditorialHeader.vue'
import AppButton from '@/components/ui/AppButton.vue'
import DemoBadge from '@/components/ui/DemoBadge.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { useAsync } from '@/composables/useAsync'
import { useLocaleRoute } from '@/composables/useLocaleRoute'
import { eventCategories, eventDate, eventsApi, type VisitorEvent } from '@/services/eventsApi'
import { heritageApi } from '@/services/heritageApi'
import ItineraryToggle from '@/components/itinerary/ItineraryToggle.vue'
import type { MapMarker } from '@/types/api'

const LeafletMap = defineAsyncComponent(() => import('@/components/map/LeafletMap.vue'))
const { t } = useI18n()
const route = useRoute()
const { locale, to } = useLocaleRoute()
const slug = computed(() => (typeof route.params.slug === 'string' ? route.params.slug : ''))
const category = ref('')
const from = ref('')
const until = ref('')
const page = ref(1)
const map = ref(false)
const selected = ref<string | null>(null)
const hasFilters = computed(() => !!(category.value || from.value || until.value))

function clearFilters() {
  category.value = from.value = until.value = ''
}

const result = useAsync(
  async () => {
    if (slug.value) return [await eventsApi.detail(slug.value, locale.value)]
    return eventsApi.list(locale.value, category.value, from.value, until.value, page.value)
  },
  { immediate: false },
)
const { data, error, loading, run } = result
watch([category, from, until, slug], () => {
  page.value = 1
})
watch(
  [locale, category, from, until, page, slug],
  () => {
    selected.value = null
    void run()
  },
  { immediate: true },
)

const detail = computed(() => (slug.value ? data.value?.[0] : undefined))
// Festivals with an approved overview, shown above the listing (past editions stay reachable there).
const festivals = useAsync(() => heritageApi.festivals(locale.value))
watch(locale, () => void festivals.run())
const detailTiming = computed(() => {
  if (!detail.value) return null
  const now = Date.now()
  if (new Date(detail.value.end_at).getTime() <= now) return 'past'
  return new Date(detail.value.start_at).getTime() <= now ? 'ongoing' : 'upcoming'
})
const selectedEvent = computed(() => data.value?.find((item) => item.slug === selected.value))
const markers = computed<MapMarker[]>(() =>
  (data.value ?? []).map((item) => ({
    slug: item.slug,
    name: item.title,
    short_description: item.summary,
    category: { slug: item.category, name: t('events.category.' + item.category) },
    category_icon: null,
    latitude: item.latitude,
    longitude: item.longitude,
    visit_duration_minutes: 0,
    is_free: item.free,
    wheelchair_access: item.accessibility,
    is_demo: item.is_demo,
    thumbnail: null,
    thumbnail_alt: '',
  })),
)
function schedule(item: VisitorEvent) {
  return (
    eventDate(item.start_at, locale.value, item.timezone) +
    ' – ' +
    eventDate(item.end_at, locale.value, item.timezone)
  )
}
</script>

<template>
  <section class="content-shell py-4 sm:py-7">
    <div v-if="!slug" class="mb-6">
      <EditorialHeader :title="t('events.nav')" :description="t('redesign.eventsLead')" />
      <div class="work-surface mt-3 flex flex-wrap items-end gap-3 p-4 sm:gap-4 sm:p-5">
        <label class="grid w-full min-w-0 gap-1 sm:w-auto"
          >{{ t('events.fields.category') }}
          <select v-model="category" class="interactive-field px-3">
            <option value="">{{ t('events.allCategories') }}</option>
            <option v-for="code in eventCategories" :key="code" :value="code">
              {{ t('events.category.' + code) }}
            </option>
          </select>
        </label>
        <label class="grid gap-1"
          >{{ t('events.from') }}<input v-model="from" type="date" class="interactive-field px-3"
        /></label>
        <label class="grid gap-1"
          >{{ t('events.to') }}<input v-model="until" type="date" class="interactive-field px-3"
        /></label>
        <AppButton variant="secondary" :aria-pressed="map" @click="map = !map">{{
          t(map ? 'events.showList' : 'events.showMap')
        }}</AppButton>
        <AppButton v-if="hasFilters" variant="quiet" @click="clearFilters">{{
          t('ux.clearFilters')
        }}</AppButton>
      </div>
      <ul
        v-if="festivals.data.value?.length"
        class="mt-4 grid gap-3 md:grid-cols-2"
        :aria-label="t('festival.listLabel')"
      >
        <li
          v-for="festival in festivals.data.value"
          :key="festival.series"
          class="rounded-[var(--sn-radius-card)] border border-ochre/40 bg-ochre-light p-4"
        >
          <p class="text-sm font-semibold tracking-wide text-ochre uppercase">{{ t('festival.kicker') }}</p>
          <h2 class="text-2xl">
            <RouterLink :to="to('festival', { series: festival.series })" class="hover:underline">{{
              festival.title
            }}</RouterLink>
          </h2>
          <p class="mt-1 line-clamp-3">{{ festival.summary }}</p>
          <p class="mt-2 text-sm text-walnut-soft">
            {{
              festival.upcoming_events
                ? t('festival.attendable', { n: festival.upcoming_events }, festival.upcoming_events)
                : t('festival.noUpcomingShort')
            }}
          </p>
        </li>
      </ul>
    </div>
    <RouterLink v-else :to="to('events')" class="mb-5 inline-block text-erenik underline">{{
      t('events.back')
    }}</RouterLink>
    <LoadingState v-if="loading" />
    <ErrorState v-else-if="error" :error="error" retryable @retry="run" />
    <article v-else-if="detail" class="grid gap-6">
      <div>
        <p class="flex flex-wrap items-center gap-2 text-sm text-erenik">
          {{ t('events.category.' + detail.category) }}
          <span
            v-if="detailTiming"
            class="rounded px-2 py-0.5 font-semibold"
            :class="
              detailTiming === 'past' ? 'bg-limestone-deep text-walnut-soft' : 'bg-info-light text-info'
            "
            >{{ t('festival.timing.' + detailTiming) }}</span
          >
        </p>
        <h1 class="text-4xl">{{ detail.title }}</h1>
        <DemoBadge v-if="detail.is_demo" class="mt-2" />
        <p class="mt-3 text-lg">{{ detail.summary }}</p>
        <div class="mt-4 flex flex-wrap gap-2">
          <ItineraryToggle
            v-if="detailTiming !== 'past'"
            :stop="{ kind: 'event', slug: detail.slug, name: detail.title }"
          />
          <AppButton
            v-if="detail.series"
            variant="secondary"
            :to="to('festival', { series: detail.series })"
            >{{ t('festival.partOf') }}</AppButton
          >
          <AppButton variant="quiet" :to="{ ...to('map'), query: { view: 'city', event: detail.slug } }">{{
            t('festival.onCityMap')
          }}</AppButton>
        </div>
      </div>
      <div class="grid gap-5 rounded-lg border border-stone bg-white p-5 sm:grid-cols-2">
        <div>
          <h2 class="font-semibold">{{ t('events.schedule') }}</h2>
          <p>
            <time :datetime="detail.start_at">{{ eventDate(detail.start_at, locale, detail.timezone) }}</time>
            – <time :datetime="detail.end_at">{{ eventDate(detail.end_at, locale, detail.timezone) }}</time>
          </p>
          <p class="text-sm text-walnut-soft">{{ detail.timezone }}</p>
          <p class="mt-2">{{ t(detail.attendance === 'fixed' ? 'events.fixed' : 'events.flexible') }}</p>
          <p v-if="detail.visit_minutes">{{ t('events.duration', { minutes: detail.visit_minutes }) }}</p>
          <ul v-if="detail.windows.length" class="mt-2 space-y-1">
            <li v-for="window in detail.windows" :key="window.start_at">
              {{ eventDate(window.start_at, locale, detail.timezone) }} –
              {{ eventDate(window.end_at, locale, detail.timezone) }}
            </li>
          </ul>
        </div>
        <div>
          <h2 class="font-semibold">{{ t('events.fields.venue') }}</h2>
          <RouterLink
            v-if="detail.place_slug"
            :to="to('place', { slug: detail.place_slug })"
            class="text-erenik underline"
            >{{ detail.venue }}</RouterLink
          >
          <p v-else>{{ detail.venue }}</p>
        </div>
        <div>
          <h2 class="font-semibold">{{ t('events.fields.organizer') }}</h2>
          <p>{{ detail.organizer }}</p>
          <p v-if="detail.contact" class="break-words">{{ detail.contact }}</p>
        </div>
        <div>
          <h2 class="font-semibold">{{ t('events.fields.accessibility') }}</h2>
          <p>{{ t('events.access.' + detail.accessibility) }}</p>
          <p v-if="detail.accessibility_notes">{{ detail.accessibility_notes }}</p>
        </div>
        <div>
          <h2 class="font-semibold">{{ t('events.fields.price') }}</h2>
          <p>
            {{
              detail.free
                ? t('events.fields.free')
                : detail.price === null
                  ? t('events.priceUnknown')
                  : new Intl.NumberFormat(locale, { style: 'currency', currency: 'EUR' }).format(
                      Number(detail.price),
                    )
            }}
          </p>
        </div>
      </div>
      <p class="whitespace-pre-line">{{ detail.description }}</p>
      <RouterLink
        v-if="detail.parent_slug"
        :to="to('event', { slug: detail.parent_slug })"
        class="text-erenik underline"
        >{{ t('events.parent') }}</RouterLink
      >
      <div v-if="detail.images.length" class="grid gap-4 sm:grid-cols-2">
        <figure v-for="photo in detail.images" :key="photo.id">
          <img
            :src="eventsApi.image(photo.id)"
            alt=""
            loading="lazy"
            class="aspect-video w-full rounded-lg object-cover"
          />
          <figcaption class="mt-1 text-sm text-walnut-soft">
            {{ t('events.photoCredit', { credit: photo.credit }) }}
          </figcaption>
        </figure>
      </div>
      <LeafletMap
        class="h-80 overflow-hidden rounded-lg"
        :markers="markers"
        :selected="detail.slug"
        :user="null"
        :label="t('events.mapLabel')"
        :you-are-here="t('map.youAreHere')"
      />
    </article>
    <template v-else-if="!slug">
      <p v-if="!data?.length" role="status" class="rounded-lg border border-stone bg-white p-5">
        {{ t('events.empty') }}
      </p>
      <template v-else-if="map">
        <LeafletMap
          class="h-96 overflow-hidden rounded-lg"
          :markers="markers"
          :selected="selected"
          :user="null"
          :label="t('events.mapLabel')"
          :you-are-here="t('map.youAreHere')"
          @select="selected = $event"
        />
        <article
          v-if="selectedEvent"
          class="mt-3 rounded-lg border border-stone bg-white p-4"
          aria-live="polite"
        >
          <h2 class="text-xl">
            <RouterLink :to="to('event', { slug: selectedEvent.slug })" class="text-erenik underline">{{
              selectedEvent.title
            }}</RouterLink>
          </h2>
          <p class="mt-2">{{ selectedEvent.summary }}</p>
          <p class="mt-1 text-sm text-walnut-soft">
            {{ schedule(selectedEvent) }} · {{ selectedEvent.venue }}
          </p>
        </article>
        <p v-else class="mt-3 text-sm text-walnut-soft">{{ t('ux.emptyEventsMap') }}</p>
      </template>
      <ul v-else class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <li
          v-for="item in data"
          :key="item.slug"
          class="grid content-start gap-2 rounded-lg border border-stone bg-white p-5"
        >
          <p class="text-sm text-erenik">{{ t('events.category.' + item.category) }}</p>
          <h2 class="text-xl">
            <RouterLink :to="to('event', { slug: item.slug })" class="underline">{{ item.title }}</RouterLink>
          </h2>
          <DemoBadge v-if="item.is_demo" />
          <p>{{ item.summary }}</p>
          <p class="text-sm text-walnut-soft">{{ schedule(item) }}</p>
          <p>{{ item.venue }}</p>
        </li>
      </ul>
      <div v-if="page > 1 || data?.length === 20" class="mt-5 flex gap-3">
        <AppButton variant="secondary" :disabled="page === 1" @click="page--">{{
          t('events.previous')
        }}</AppButton>
        <AppButton variant="secondary" :disabled="data?.length !== 20" @click="page++">{{
          t('events.next')
        }}</AppButton>
      </div>
    </template>
  </section>
</template>
