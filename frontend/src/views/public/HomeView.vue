<script setup lang="ts">
import { Footprints, Landmark, Route as RouteIcon } from 'lucide-vue-next'
import { computed, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import CategoryIcon from '@/components/place/CategoryIcon.vue'
import EditorialHeader from '@/components/layout/EditorialHeader.vue'
import PlaceListItem from '@/components/place/PlaceListItem.vue'
import AppButton from '@/components/ui/AppButton.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { useAsync } from '@/composables/useAsync'
import { useLocaleRoute } from '@/composables/useLocaleRoute'
import { publicApi } from '@/services/publicApi'
import { toursApi } from '@/services/toursApi'

const { t } = useI18n()
const { locale, to } = useLocaleRoute()

const categories = useAsync(() => publicApi.categories(locale.value))
const places = useAsync(() => publicApi.places(locale.value, { size: 6 }))
// "Experience Gjakova": the official tour, the street-level walk of its route and the museum story, linked as one
// journey. Each card appears only when its content is actually published.
const MUSEUM = 'muzeu-etnografik-gjakove'
const tours = useAsync(() => toursApi.list(locale.value))
const museum = useAsync(() => publicApi.place(locale.value, MUSEUM).catch(() => null))
// Feature the tour that is most complete for visitors (share of stops with a published place), as the map does.
const featured = computed(() => {
  const share = (x: { stops: number; available_stops: number }) => (x.stops ? x.available_stops / x.stops : 0)
  return [...(tours.data.value ?? [])].sort((a, b) => share(b) - share(a))[0] ?? null
})
const streetWalk = import.meta.env.DEV // the 3D city view (and its street walk) is enabled in development builds

watch(locale, () => {
  void categories.run()
  void places.run()
  void tours.run()
  void museum.run()
})
</script>

<template>
  <section class="content-shell pt-4 sm:pt-7">
    <EditorialHeader :title="t('home.title')" :description="t('home.lead')" tall>
      <div class="flex flex-wrap gap-2.5">
        <RouterLink
          :to="to('explore')"
          class="inline-flex min-h-11 items-center justify-center rounded-xl bg-limestone px-4 font-bold text-erenik-dark hover:bg-ochre-light sm:px-5"
        >
          {{ t('home.startExploring') }}
        </RouterLink>
        <RouterLink
          :to="to('map')"
          class="inline-flex min-h-11 items-center justify-center rounded-xl border border-limestone/70 bg-walnut/65 px-4 font-bold hover:bg-erenik-dark sm:px-5"
        >
          {{ t('home.openMap') }}
        </RouterLink>
        <RouterLink
          :to="to('tours')"
          class="inline-flex min-h-11 items-center justify-center rounded-xl border border-limestone/70 bg-walnut/65 px-4 font-bold hover:bg-erenik-dark sm:px-5"
        >
          {{ t('tours.title') }}
        </RouterLink>
      </div>
    </EditorialHeader>
  </section>

  <section
    v-if="featured || museum.data.value"
    class="mx-auto max-w-6xl px-4 pt-10 sm:px-6"
    aria-labelledby="experience-title"
    data-testid="home-experience"
  >
    <h2 id="experience-title" class="text-2xl">{{ t('home.experienceTitle') }}</h2>
    <p class="mt-1 text-walnut-soft">{{ t('home.experienceLead') }}</p>
    <ul class="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
      <li v-if="featured">
        <RouterLink
          :to="to('tour', { slug: featured.slug })"
          class="group flex h-full flex-col rounded-[var(--sn-radius-card)] bg-walnut p-5 text-white shadow-[var(--sn-shadow-card)] hover:bg-charcoal"
        >
          <span
            class="flex items-center gap-2 text-sm font-semibold tracking-wide text-ochre-light uppercase"
          >
            <RouteIcon class="size-4" aria-hidden="true" />{{ t('home.officialTour') }}
          </span>
          <span class="mt-2 font-serif text-xl leading-tight font-bold">{{ featured.title }}</span>
          <span class="mt-2 text-sm text-limestone">{{
            featured.min_minutes
              ? t('home.tourFacts', {
                  stops: featured.stops,
                  min: featured.min_minutes,
                  max: featured.max_minutes ?? featured.min_minutes,
                })
              : t('tours.stopsCount', { n: featured.stops }, featured.stops)
          }}</span>
          <span class="mt-auto pt-4 font-semibold text-ochre-light group-hover:underline">{{
            t('home.openTour')
          }}</span>
        </RouterLink>
      </li>
      <li v-if="featured && streetWalk">
        <RouterLink
          :to="{ ...to('map'), query: { view: 'city', tour: featured.slug, walk: '1' } }"
          class="group flex h-full flex-col rounded-[var(--sn-radius-card)] bg-forest p-5 text-white shadow-[var(--sn-shadow-card)] hover:brightness-110"
          data-testid="home-street-walk"
        >
          <span class="flex items-center gap-2 text-sm font-semibold tracking-wide text-ivory/90 uppercase">
            <Footprints class="size-4" aria-hidden="true" />{{ t('home.streetWalk') }}
          </span>
          <span class="mt-2 font-serif text-xl leading-tight font-bold">{{ t('home.streetWalkTitle') }}</span>
          <span class="mt-2 text-sm text-ivory/90">{{ t('home.streetWalkLead') }}</span>
          <span class="mt-auto pt-4 font-semibold group-hover:underline">{{ t('home.startWalk') }}</span>
        </RouterLink>
      </li>
      <li v-if="museum.data.value">
        <RouterLink
          :to="
            museum.data.value.has_heritage ? to('heritage', { slug: MUSEUM }) : to('place', { slug: MUSEUM })
          "
          class="group flex h-full flex-col rounded-[var(--sn-radius-card)] bg-white p-5 shadow-[var(--sn-shadow-card)] ring-1 ring-stone hover:ring-gold"
        >
          <span class="flex items-center gap-2 text-sm font-semibold tracking-wide text-gold uppercase">
            <Landmark class="size-4" aria-hidden="true" />{{ t('home.museumStory') }}
          </span>
          <span class="mt-2 font-serif text-xl leading-tight font-bold">{{ museum.data.value.name }}</span>
          <span class="mt-2 line-clamp-3 text-sm text-walnut-soft">{{
            museum.data.value.short_description
          }}</span>
          <span class="mt-auto pt-4 font-semibold text-erenik group-hover:underline">{{
            t('home.openMuseum')
          }}</span>
        </RouterLink>
      </li>
    </ul>
  </section>

  <section class="mx-auto max-w-6xl px-4 pt-14 sm:px-6" aria-labelledby="categories-title">
    <h2 id="categories-title" class="text-2xl">{{ t('home.categoriesTitle') }}</h2>
    <LoadingState v-if="categories.loading.value && !categories.data.value" />
    <ErrorState
      v-else-if="categories.error.value"
      class="mt-4"
      :error="categories.error.value"
      retryable
      @retry="categories.run"
    />
    <ul v-else class="mt-4 grid border-t border-stone sm:grid-cols-2 sm:gap-x-10 lg:grid-cols-3">
      <li v-for="category in categories.data.value" :key="category.slug" class="border-b border-stone">
        <RouterLink
          :to="{ ...to('explore'), query: { category: category.slug } }"
          class="flex min-h-14 items-center gap-3 py-2 hover:text-erenik"
        >
          <CategoryIcon :name="category.icon" class="size-5 shrink-0 text-erenik" />
          <span class="flex-1 font-medium">{{ category.name }}</span>
          <span class="text-sm text-walnut-soft tabular-nums">{{ category.place_count }}</span>
        </RouterLink>
      </li>
    </ul>
  </section>

  <section class="mx-auto max-w-6xl px-4 pt-14 sm:px-6" aria-labelledby="places-title">
    <div class="flex items-baseline justify-between gap-4">
      <h2 id="places-title" class="text-2xl">{{ t('home.placesTitle') }}</h2>
      <AppButton v-if="places.data.value?.total" variant="quiet" :to="to('explore')">{{
        t('home.seeAll')
      }}</AppButton>
    </div>
    <LoadingState v-if="places.loading.value && !places.data.value" />
    <ErrorState
      v-else-if="places.error.value"
      class="mt-4"
      :error="places.error.value"
      retryable
      @retry="places.run"
    />
    <p v-else-if="!places.data.value?.items.length" class="mt-4 text-walnut-soft">
      {{ t('home.placesEmpty') }}
    </p>
    <ul v-else class="mt-4 grid gap-x-10 gap-y-8 border-t border-stone pt-6 md:grid-cols-2">
      <li v-for="place in places.data.value.items" :key="place.slug">
        <PlaceListItem :place="place" />
      </li>
    </ul>
  </section>
</template>
