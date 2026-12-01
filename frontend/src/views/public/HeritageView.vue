<script setup lang="ts">
/**
 * Digital heritage page for a published place with approved storytelling sections (first: the Ethnographic
 * Museum). Only approved text is shown; an empty section is left out. The hero uses an approved cover photo only;
 * without one the page uses a plain typographic header rather than a stock or generic image. A 3D model appears
 * only when a rights-confirmed model exists, and never the development placeholder.
 */
import { ArrowLeft, Box, Map as MapIcon, MapPin } from 'lucide-vue-next'
import { computed, defineAsyncComponent, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import CollectionBrowser from '@/components/heritage/CollectionBrowser.vue'
import ExpandableStory from '@/components/heritage/ExpandableStory.vue'
import FactCards from '@/components/heritage/FactCards.vue'
import SourceNote from '@/components/heritage/SourceNote.vue'
import StoryTimeline from '@/components/heritage/StoryTimeline.vue'
import ItineraryToggle from '@/components/itinerary/ItineraryToggle.vue'
import PlaceImage from '@/components/place/PlaceImage.vue'
import AppButton from '@/components/ui/AppButton.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { useAsync } from '@/composables/useAsync'
import { useLocaleRoute } from '@/composables/useLocaleRoute'
import { COLLECTION_SECTIONS, heritageApi, type StorySection } from '@/services/heritageApi'
import { publicApi } from '@/services/publicApi'
import type { MapMarker } from '@/types/api'
import { distanceParts } from '@/utils/format'

const Model3DViewer = defineAsyncComponent(() => import('@/components/place/Model3DViewer.vue'))
const LeafletMap = defineAsyncComponent(() => import('@/components/map/LeafletMap.vue'))

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const { locale, to } = useLocaleRoute()
const slug = computed(() => String(route.params.slug))
const other = computed(() => (locale.value === 'sq' ? 'en' : 'sq'))
const previousRoute = router.resolve(String(window.history.state?.back ?? '/'))
const cameFromMap = previousRoute.name === 'map' && previousRoute.query.place === slug.value

const page = useAsync(async () => {
  const [place, story] = await Promise.all([
    publicApi.place(locale.value, slug.value),
    heritageApi.place(locale.value, slug.value),
  ])
  // The name in the other language (the museum is presented in Albanian and English).
  const otherName = await publicApi
    .place(other.value, slug.value)
    .then((p) => p.name)
    .catch(() => null)
  return { place, story, otherName }
})
watch([locale, slug], () => void page.run())

const sections = computed(() => page.data.value?.story.sections ?? [])
function section(key: string): StorySection | undefined {
  return sections.value.find((s) => s.section === key)
}
const history = computed(() => section('history'))
const architecture = computed(() => section('architecture'))
const exhibitions = computed(() => section('exhibitions'))
const collections = computed(() =>
  COLLECTION_SECTIONS.map((key) => section(key)).filter((s): s is StorySection => !!s),
)
const place = computed(() => page.data.value?.place)
const hero = computed(() => place.value?.images[0] ?? null)
// The development placeholder (a generic bridge) must never be presented as this landmark.
const model = computed(() =>
  place.value?.model_3d && !place.value.model_3d.is_placeholder ? place.value.model_3d : null,
)
const marker = computed<MapMarker[]>(() =>
  place.value
    ? [
        {
          slug: place.value.slug,
          name: place.value.name,
          short_description: place.value.short_description,
          category: place.value.category,
          category_icon: null,
          latitude: place.value.latitude,
          longitude: place.value.longitude,
          visit_duration_minutes: place.value.visit_duration_minutes,
          is_free: place.value.is_free,
          wheelchair_access: place.value.wheelchair_access,
          is_demo: place.value.is_demo,
          thumbnail: null,
          thumbnail_alt: '',
        },
      ]
    : [],
)
const jump = computed(() =>
  [
    history.value && { id: 'story-history', label: history.value.title },
    architecture.value && { id: 'story-architecture', label: architecture.value.title },
    exhibitions.value && { id: 'story-exhibitions', label: exhibitions.value.title },
    collections.value.length && { id: 'story-collections', label: t('heritage.collections') },
    model.value && { id: 'story-3d', label: t('heritage.model') },
    place.value?.nearby.length && { id: 'story-nearby', label: t('heritage.nearby') },
  ].filter((x): x is { id: string; label: string } => !!x),
)
watch(
  () => place.value?.name,
  (name) => {
    if (name) document.title = `${name} – ${t('app.name')}`
  },
)
</script>

<template>
  <div class="mx-auto max-w-6xl px-4 py-6 sm:px-6 sm:py-8">
    <button
      v-if="cameFromMap"
      type="button"
      class="inline-flex min-h-11 items-center gap-1 text-erenik hover:underline"
      @click="router.back()"
    >
      <ArrowLeft class="size-4" aria-hidden="true" />{{ t('mapUi.backToMap') }}
    </button>
    <RouterLink
      v-else
      :to="to('place', { slug })"
      class="inline-flex min-h-11 items-center gap-1 text-erenik hover:underline"
    >
      <ArrowLeft class="size-4" aria-hidden="true" />{{ t('heritage.backToPlace') }}
    </RouterLink>

    <LoadingState v-if="page.loading.value && !page.data.value" />
    <ErrorState
      v-else-if="page.error.value"
      class="mt-6"
      :error="page.error.value"
      retryable
      @retry="page.run"
    />

    <article v-else-if="place" class="mt-2">
      <p v-if="place.is_demo" class="mb-6 border-l-4 border-ochre bg-ochre-light px-4 py-3" role="note">
        {{ t('place.demoBanner') }}
      </p>

      <!-- Hero: an approved photo when there is one, otherwise a typographic band (no stand-in imagery). -->
      <header
        class="relative isolate overflow-hidden rounded-[var(--sn-radius-editorial)] text-white"
        :class="hero ? 'min-h-[18rem] sm:min-h-[24rem]' : 'bg-walnut'"
      >
        <template v-if="hero">
          <PlaceImage
            :image="hero"
            eager
            sizes="(min-width: 1152px) 1100px, 100vw"
            class="absolute inset-0 -z-20 h-full w-full"
          />
          <div
            class="absolute inset-0 -z-10 bg-[linear-gradient(0deg,#2c1814f0_0%,#2c181480_60%,#2c181420_100%)]"
            aria-hidden="true"
          />
        </template>
        <div
          class="flex h-full flex-col justify-end px-5 pt-16 pb-6 sm:px-10 sm:pb-10"
          :class="hero ? 'min-h-[18rem] sm:min-h-[24rem]' : ''"
        >
          <p class="font-semibold tracking-wide text-ochre-light uppercase">{{ place.category.name }}</p>
          <h1 class="mt-1 max-w-3xl text-4xl leading-tight sm:text-5xl" :lang="locale">{{ place.name }}</h1>
          <p
            v-if="page.data.value?.otherName && page.data.value.otherName !== place.name"
            class="mt-1 text-xl text-limestone"
            :lang="other"
          >
            {{ page.data.value.otherName }}
          </p>
          <p class="mt-3 max-w-2xl text-lg text-limestone">{{ place.short_description }}</p>
          <div class="mt-5 flex flex-wrap gap-2">
            <ItineraryToggle :stop="{ kind: 'place', slug: place.slug, name: place.name }" />
            <AppButton variant="secondary" :to="{ ...to('map'), query: { place: place.slug, view: 'city' } }">
              <MapIcon class="size-4" aria-hidden="true" />{{ t('heritage.onMap') }}
            </AppButton>
          </div>
        </div>
        <p v-if="hero?.credit" class="absolute end-2 bottom-2 rounded bg-walnut/85 px-2 py-1 text-xs">
          {{ t('place.photoCredit', { credit: hero.credit }) }}
        </p>
      </header>

      <nav
        v-if="jump.length > 1"
        :aria-label="t('heritage.contents')"
        class="sticky top-0 z-10 -mx-4 mt-4 overflow-x-auto bg-limestone/95 px-4 py-2 backdrop-blur sm:mx-0 sm:rounded-full sm:px-2"
      >
        <ul class="flex gap-1">
          <li v-for="item in jump" :key="item.id">
            <a
              :href="`#${item.id}`"
              class="inline-flex min-h-11 items-center rounded-full px-3 whitespace-nowrap hover:bg-erenik-light"
            >
              {{ item.label }}
            </a>
          </li>
        </ul>
      </nav>

      <p v-if="!sections.length" class="mt-8 max-w-prose text-lg text-walnut-soft">
        {{ t('heritage.noStory') }}
      </p>

      <section
        v-if="history"
        id="story-history"
        class="mt-10 grid scroll-mt-20 gap-6 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]"
        aria-labelledby="h-history"
      >
        <div>
          <h2 id="h-history" class="text-3xl">{{ history.title }}</h2>
          <p class="mt-3 max-w-prose text-lg whitespace-pre-line">{{ history.body }}</p>
          <SourceNote
            :label="history.source_label"
            :pages="history.source_pages"
            :url="history.source_url"
            :other-language="history.locale !== locale"
          />
        </div>
        <StoryTimeline
          v-if="history.highlights.length"
          :items="history.highlights"
          :label="t('heritage.timeline')"
        />
      </section>

      <section
        v-if="architecture"
        id="story-architecture"
        class="mt-12 scroll-mt-20"
        aria-labelledby="h-architecture"
      >
        <h2 id="h-architecture" class="text-3xl">{{ architecture.title }}</h2>
        <p class="mt-3 max-w-prose text-lg whitespace-pre-line">{{ architecture.body }}</p>
        <FactCards
          v-if="architecture.highlights.length"
          class="mt-5"
          tone="warm"
          :items="architecture.highlights"
          :label="t('heritage.features')"
        />
        <SourceNote
          :label="architecture.source_label"
          :pages="architecture.source_pages"
          :url="architecture.source_url"
          :other-language="architecture.locale !== locale"
        />
      </section>

      <section
        v-if="exhibitions"
        id="story-exhibitions"
        class="mt-12 scroll-mt-20"
        aria-labelledby="h-exhibitions"
      >
        <h2 id="h-exhibitions" class="text-3xl">{{ t('heritage.exhibitions') }}</h2>
        <ExpandableStory
          class="mt-4"
          :section="exhibitions"
          open
          :other-language="exhibitions.locale !== locale"
          :items-label="t('heritage.exhibits')"
        />
      </section>

      <section
        v-if="collections.length"
        id="story-collections"
        class="mt-12 scroll-mt-20"
        aria-labelledby="h-collections"
      >
        <h2 id="h-collections" class="text-3xl">{{ t('heritage.collections') }}</h2>
        <p class="mt-2 max-w-prose text-walnut-soft">{{ t('heritage.collectionsLead') }}</p>
        <CollectionBrowser class="mt-4" :sections="collections" :page-locale="locale" />
      </section>

      <section v-if="model" id="story-3d" class="mt-12 scroll-mt-20" aria-labelledby="h-3d">
        <h2 id="h-3d" class="flex items-center gap-2 text-3xl">
          <Box class="size-7 text-erenik" aria-hidden="true" />{{ t('heritage.model') }}
        </h2>
        <Model3DViewer class="mt-4" :model="model" :poster="hero" :place-name="place.name" />
      </section>

      <section class="mt-12 grid gap-6 lg:grid-cols-2" aria-labelledby="h-location">
        <div>
          <h2 id="h-location" class="flex items-center gap-2 text-3xl">
            <MapPin class="size-7 text-erenik" aria-hidden="true" />{{ t('heritage.location') }}
          </h2>
          <p v-if="place.address" class="mt-3">{{ place.address }}</p>
          <div class="mt-4 flex flex-wrap gap-2">
            <AppButton :to="{ ...to('map'), query: { place: place.slug } }">{{
              t('place.showOnMap')
            }}</AppButton>
            <AppButton variant="secondary" :to="to('place', { slug: place.slug })">{{
              t('heritage.visitInfo')
            }}</AppButton>
          </div>
        </div>
        <div class="relative h-64 overflow-hidden rounded-[var(--sn-radius-card)] ring-1 ring-stone">
          <LeafletMap
            :markers="marker"
            :selected="place.slug"
            :user="null"
            :label="t('heritage.location')"
            :you-are-here="t('map.youAreHere')"
          />
        </div>
      </section>

      <section
        v-if="place.nearby.length"
        id="story-nearby"
        class="mt-12 scroll-mt-20"
        aria-labelledby="h-nearby"
      >
        <h2 id="h-nearby" class="text-3xl">{{ t('heritage.nearby') }}</h2>
        <ul class="mt-4 grid gap-3 sm:grid-cols-2">
          <li
            v-for="near in place.nearby"
            :key="near.slug"
            class="flex items-center gap-3 rounded-[var(--sn-radius-card)] border border-stone bg-white p-3"
          >
            <PlaceImage
              v-if="near.image"
              :image="near.image"
              sizes="64px"
              class="size-16 shrink-0 rounded-md"
            />
            <div class="min-w-0 flex-1">
              <RouterLink
                :to="to('place', { slug: near.slug })"
                class="font-semibold text-erenik hover:underline"
                >{{ near.name }}</RouterLink
              >
              <p class="text-sm text-walnut-soft">
                {{ near.category.name }},
                {{ t(distanceParts(near.distance_meters).key, { n: distanceParts(near.distance_meters).n }) }}
              </p>
            </div>
            <ItineraryToggle :stop="{ kind: 'place', slug: near.slug, name: near.name }" />
          </li>
        </ul>
        <p class="mt-2 text-sm text-walnut-soft">{{ t('heritage.straightLine') }}</p>
      </section>
    </article>
  </div>
</template>
