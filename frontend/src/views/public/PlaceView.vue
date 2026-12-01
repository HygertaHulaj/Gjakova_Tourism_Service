<script setup lang="ts">
/**
 * A place's page: photos, story, and the practical facts a visitor needs on the spot (hours, price, access,
 * contact), then nearby places. This is also the page QR codes lead to (Phase 8).
 */
import {
  Accessibility,
  ArrowLeft,
  Clock,
  Globe,
  Landmark,
  Mail,
  MapPin,
  Phone,
  Ticket,
} from 'lucide-vue-next'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import OpeningHours from '@/components/place/OpeningHours.vue'
import Model3DViewer from '@/components/place/Model3DViewer.vue'
import PlaceImage from '@/components/place/PlaceImage.vue'
import PhotoLightbox from '@/components/place/PhotoLightbox.vue'
import AppButton from '@/components/ui/AppButton.vue'
import ItineraryToggle from '@/components/itinerary/ItineraryToggle.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { useAsync } from '@/composables/useAsync'
import { useLocaleRoute } from '@/composables/useLocaleRoute'
import { publicApi } from '@/services/publicApi'
import { distanceParts, formatDate } from '@/utils/format'

const { t } = useI18n()
const route = useRoute()
const { locale, to } = useLocaleRoute()
const slug = computed(() => String(route.params.slug))

const place = useAsync(() => publicApi.place(locale.value, slug.value))
watch([locale, slug], () => {
  selected.value = 0
  void place.run()
})

const selected = ref(0)
const lightbox = ref(false)
const current = computed(() => place.data.value?.images[selected.value] ?? null)
const notFound = computed(() => place.error.value?.status === 404)

watch(
  () => place.data.value?.name,
  (name) => {
    if (name) document.title = `${name} – ${t('app.name')}`
  },
)
</script>

<template>
  <div class="mx-auto max-w-6xl px-4 py-6 sm:px-6 sm:py-10">
    <RouterLink
      :to="to('explore')"
      class="inline-flex min-h-11 items-center gap-1 text-erenik hover:underline"
    >
      <ArrowLeft class="size-4" aria-hidden="true" />
      {{ t('place.back') }}
    </RouterLink>

    <LoadingState v-if="place.loading.value && !place.data.value" />

    <section v-else-if="notFound" class="max-w-xl py-10">
      <h1 class="text-3xl">{{ t('place.notFoundTitle') }}</h1>
      <p class="mt-3 text-lg text-walnut-soft">{{ t('place.notFoundText') }}</p>
      <AppButton class="mt-8" :to="to('explore')">{{ t('place.back') }}</AppButton>
    </section>

    <ErrorState
      v-else-if="place.error.value"
      class="mt-6"
      :error="place.error.value"
      retryable
      @retry="place.run"
    />

    <article v-else-if="place.data.value" class="mt-2">
      <p
        v-if="place.data.value.is_demo"
        class="mb-6 border-l-4 border-ochre bg-ochre-light px-4 py-3"
        role="note"
      >
        {{ t('place.demoBanner') }}
      </p>

      <header>
        <p class="flex flex-wrap items-center gap-2 text-walnut-soft">
          {{ place.data.value.category.name }}
          <span
            v-if="place.data.value.kind === 'business'"
            class="rounded bg-erenik-light px-2 py-0.5 text-sm text-erenik"
            >{{ t('locations.businessLabel') }}</span
          >
        </p>
        <h1 class="mt-1 text-3xl sm:text-4xl">{{ place.data.value.name }}</h1>
        <p class="mt-3 max-w-2xl text-lg">{{ place.data.value.short_description }}</p>
        <div class="mt-4 flex flex-wrap gap-2">
          <AppButton
            v-if="place.data.value.has_heritage"
            :to="to('heritage', { slug: place.data.value.slug })"
          >
            <Landmark class="size-4" aria-hidden="true" />{{ t('map.exploreHeritage') }}
          </AppButton>
          <ItineraryToggle
            :stop="{ kind: 'place', slug: place.data.value.slug, name: place.data.value.name }"
          />
        </div>
      </header>

      <div class="mt-8 grid gap-10 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <div class="min-w-0">
          <figure v-if="current" class="m-0">
            <button
              type="button"
              class="block w-full cursor-zoom-in overflow-hidden rounded-lg"
              :aria-label="t('gallery.open', { n: selected + 1, total: place.data.value.images.length })"
              @click="lightbox = true"
            >
              <PlaceImage
                :image="current"
                eager
                sizes="(min-width: 1024px) 700px, 100vw"
                class="aspect-[4/3] w-full rounded-lg"
              />
            </button>
            <figcaption v-if="current.caption || current.credit" class="mt-2 text-sm text-walnut-soft">
              {{ current.caption }}
              <span v-if="current.credit">{{ t('place.photoCredit', { credit: current.credit }) }}</span>
            </figcaption>
          </figure>
          <ul v-if="place.data.value.images.length > 1" class="mt-3 flex gap-2 overflow-x-auto pb-1">
            <li v-for="(image, i) in place.data.value.images" :key="image.urls.sm">
              <button
                type="button"
                class="block size-16 overflow-hidden rounded-md border-2"
                :class="i === selected ? 'border-ochre' : 'border-transparent'"
                :aria-pressed="i === selected"
                :aria-label="t('place.photo', { n: i + 1, total: place.data.value.images.length })"
                @click="selected = i"
              >
                <PlaceImage :image="image" sizes="64px" class="size-full" />
              </button>
            </li>
          </ul>

          <PhotoLightbox
            v-if="lightbox && place.data.value.images.length"
            :images="place.data.value.images"
            :start="selected"
            :label="t('gallery.label', { name: place.data.value.name })"
            @close="(i) => ((selected = i), (lightbox = false))"
          />
          <div v-if="place.data.value.description" class="mt-8 max-w-prose space-y-4 whitespace-pre-line">
            {{ place.data.value.description }}
          </div>
          <section
            v-if="place.data.value.kind === 'business' && place.data.value.services"
            class="mt-8 max-w-prose"
            aria-labelledby="services-title"
          >
            <h2 id="services-title" class="text-2xl">{{ t('locations.services') }}</h2>
            <p class="mt-3 whitespace-pre-line">{{ place.data.value.services }}</p>
          </section>
          <Model3DViewer
            v-if="place.data.value.model_3d"
            id="model-3d"
            class="mt-10 scroll-mt-20"
            :model="place.data.value.model_3d"
            :poster="place.data.value.images[0] ?? null"
            :place-name="place.data.value.name"
          />
          <section v-if="place.data.value.history" class="mt-10 max-w-prose" aria-labelledby="history-title">
            <h2 id="history-title" class="text-2xl">{{ t('place.history') }}</h2>
            <div class="mt-3 whitespace-pre-line">{{ place.data.value.history }}</div>
          </section>
        </div>

        <aside class="space-y-8" :aria-label="t('place.visit')">
          <section aria-labelledby="visit-title" class="rounded-lg bg-white p-5 ring-1 ring-stone">
            <h2 id="visit-title" class="text-xl">{{ t('place.visit') }}</h2>
            <dl class="mt-4 space-y-3">
              <div class="flex gap-3">
                <dt><Clock class="mt-0.5 size-5 text-erenik" :aria-label="t('place.duration')" /></dt>
                <dd>{{ t('common.minutes', { n: place.data.value.visit_duration_minutes }) }}</dd>
              </div>
              <div class="flex gap-3">
                <dt><Ticket class="mt-0.5 size-5 text-erenik" :aria-label="t('place.price')" /></dt>
                <dd>
                  <template v-if="place.data.value.is_free">{{ t('common.free') }}</template>
                  <template v-else-if="place.data.value.admission_fee">
                    {{ t('place.priceFee', { amount: place.data.value.admission_fee }) }}
                  </template>
                  <template v-else-if="!place.data.value.price_notes">{{ t('place.priceUnknown') }}</template>
                  <span v-if="place.data.value.price_notes" class="block text-sm text-walnut-soft">
                    {{ place.data.value.price_notes }}
                  </span>
                </dd>
              </div>
              <div class="flex gap-3">
                <dt>
                  <Accessibility class="mt-0.5 size-5 text-erenik" :aria-label="t('place.accessibility')" />
                </dt>
                <dd>
                  {{ t(`wheelchair.${place.data.value.wheelchair_access}`) }}
                  <span v-if="place.data.value.accessibility_notes" class="block text-sm text-walnut-soft">
                    {{ place.data.value.accessibility_notes }}
                  </span>
                </dd>
              </div>
            </dl>

            <h3 class="mt-6 font-sans text-base font-bold">{{ t('place.hours') }}</h3>
            <OpeningHours class="mt-2" :hours="place.data.value.opening_hours" />
          </section>

          <section
            v-if="
              place.data.value.address ||
              place.data.value.phone ||
              place.data.value.email ||
              place.data.value.website
            "
            aria-labelledby="contact-title"
          >
            <h2 id="contact-title" class="text-xl">{{ t('place.contact') }}</h2>
            <ul class="mt-3 space-y-2">
              <li v-if="place.data.value.address" class="flex gap-3">
                <MapPin class="mt-0.5 size-5 shrink-0 text-erenik" :aria-label="t('place.address')" />
                {{ place.data.value.address }}
              </li>
              <li v-if="place.data.value.phone">
                <a
                  :href="`tel:${place.data.value.phone.replace(/\s/g, '')}`"
                  class="flex min-h-11 items-center gap-3 text-erenik underline"
                >
                  <Phone class="size-5 shrink-0" :aria-label="t('place.phone')" />
                  {{ place.data.value.phone }}
                </a>
              </li>
              <li v-if="place.data.value.email">
                <a
                  :href="`mailto:${place.data.value.email}`"
                  class="flex min-h-11 items-center gap-3 text-erenik underline"
                >
                  <Mail class="size-5 shrink-0" :aria-label="t('place.email')" />
                  {{ place.data.value.email }}
                </a>
              </li>
              <li v-if="place.data.value.website">
                <a
                  :href="place.data.value.website"
                  target="_blank"
                  rel="noopener noreferrer"
                  class="flex min-h-11 items-center gap-3 break-all text-erenik underline"
                  :aria-label="t('place.openWebsite')"
                >
                  <Globe class="size-5 shrink-0" aria-hidden="true" />
                  {{ place.data.value.website.replace(/^https?:\/\//, '') }}
                </a>
              </li>
            </ul>
          </section>

          <AppButton
            variant="secondary"
            block
            :to="{ ...to('map'), query: { place: place.data.value.slug } }"
          >
            <MapPin class="size-4" aria-hidden="true" />
            {{ t('place.showOnMap') }}
          </AppButton>

          <a
            v-if="place.data.value.kind === 'business'"
            :href="
              'https://www.google.com/maps/dir/?api=1&destination=' +
              encodeURIComponent(place.data.value.latitude + ',' + place.data.value.longitude)
            "
            target="_blank"
            rel="noopener noreferrer"
            class="inline-flex min-h-11 items-center text-erenik underline"
          >
            {{ t('locations.directions') }}
          </a>
          <p v-if="place.data.value.verified_at" class="text-sm text-walnut-soft">
            {{
              t(place.data.value.kind === 'business' ? 'locations.reviewed' : 'place.verified', {
                date: formatDate(place.data.value.verified_at, locale),
              })
            }}
          </p>
        </aside>
      </div>

      <section v-if="place.data.value.nearby.length" class="mt-14" aria-labelledby="nearby-title">
        <h2 id="nearby-title" class="text-2xl">{{ t('place.nearby') }}</h2>
        <ul class="mt-4 grid gap-4 border-t border-stone pt-4 sm:grid-cols-2">
          <li v-for="near in place.data.value.nearby" :key="near.slug" class="flex items-center gap-3">
            <PlaceImage
              v-if="near.image"
              :image="near.image"
              sizes="64px"
              class="size-16 shrink-0 rounded-md"
            />
            <div>
              <RouterLink
                :to="to('place', { slug: near.slug })"
                class="font-medium text-erenik hover:underline"
              >
                {{ near.name }}
              </RouterLink>
              <p class="text-sm text-walnut-soft">
                {{ near.category.name }},
                {{ t(distanceParts(near.distance_meters).key, { n: distanceParts(near.distance_meters).n }) }}
              </p>
            </div>
          </li>
        </ul>
      </section>
    </article>
  </div>
</template>
