<script setup lang="ts">
/**
 * Information card for a selected place on the map. Uses only published data: the approved cover photo (no stand-in
 * imagery), the verified name and category, and a short introduction from the approved history or description.
 * The 3D action is offered only when a model exists; the development placeholder is labelled as a demo model.
 */
import { ArrowRight, BadgeCheck, Box, Clock, Landmark } from 'lucide-vue-next'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import ItineraryToggle from '@/components/itinerary/ItineraryToggle.vue'
import PlaceImage from '@/components/place/PlaceImage.vue'
import AppButton from '@/components/ui/AppButton.vue'
import DemoBadge from '@/components/ui/DemoBadge.vue'
import { useLocaleRoute } from '@/composables/useLocaleRoute'
import { publicApi } from '@/services/publicApi'
import type { MapMarker, PlaceDetail } from '@/types/api'
import { provenanceOf } from '@/map/landmarkPlacements'
import { formatDate } from '@/utils/format'

const props = defineProps<{
  marker: MapMarker
  /** The city view has this landmark's model loaded and can open it in place. */
  modelInMap: boolean
  nearby: { item: MapMarker; meters: number }[]
  distanceLabel: (meters: number) => string
  fromUser: string | null
  titleId: string
}>()
const emit = defineEmits<{ select: [slug: string]; openModel: [] }>()
const { t } = useI18n()
const { locale, to } = useLocaleRoute()
const provenance = computed(() => provenanceOf(props.marker.slug))

const cache = new Map<string, PlaceDetail>()
const detail = ref<PlaceDetail | null>(null)
watch(
  () => [props.marker.slug, locale.value] as const,
  async ([slug, lang]) => {
    const key = lang + ':' + slug
    detail.value = cache.get(key) ?? null
    if (detail.value) return
    try {
      const loaded = await publicApi.place(lang, slug)
      cache.set(key, loaded)
      if (props.marker.slug === slug) detail.value = loaded
    } catch {
      detail.value = null // the card still works from the marker data
    }
  },
  { immediate: true },
)

const photo = computed(() => detail.value?.images[0] ?? null)
const intro = computed(() => {
  const text = detail.value?.history || detail.value?.description || ''
  if (!text) return null
  const first = text.split(/\n\s*\n/)[0]!.trim()
  return first.length > 260 ? first.slice(0, 257).replace(/\s+\S*$/, '') + '…' : first
})
const model = computed(() => detail.value?.model_3d ?? null)
</script>

<template>
  <article>
    <figure v-if="photo" class="-mx-4 mb-3">
      <PlaceImage :image="photo" sizes="(min-width: 768px) 376px, 100vw" class="aspect-[16/9] w-full" />
      <figcaption v-if="photo.credit" class="px-4 pt-1 text-xs text-walnut-soft">
        {{ t('place.photoCredit', { credit: photo.credit }) }}
      </figcaption>
    </figure>
    <p class="flex flex-wrap items-center gap-2 text-sm font-semibold text-ochre">
      {{ marker.category.name }}
      <span v-if="marker.kind === 'business'" class="rounded bg-erenik-light px-2 py-0.5 text-erenik">{{
        t('locations.businessLabel')
      }}</span>
      <DemoBadge v-if="marker.is_demo" />
    </p>
    <h2 :id="titleId" class="mt-1 text-2xl leading-tight">{{ marker.name }}</h2>
    <p v-if="detail?.verified_at" class="mt-1 flex items-center gap-1 text-xs text-success">
      <BadgeCheck class="size-3.5" aria-hidden="true" />
      {{ t('place.verified', { date: formatDate(detail.verified_at, locale) }) }}
    </p>
    <p class="mt-2 text-walnut">{{ intro ?? marker.short_description }}</p>
    <p class="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-sm text-walnut-soft">
      <span class="inline-flex items-center gap-1">
        <Clock class="size-4 text-erenik" aria-hidden="true" />
        {{ t('common.minutes', { n: marker.visit_duration_minutes }) }}
      </span>
      <span v-if="marker.is_free">{{ t('common.free') }}</span>
      <span v-if="fromUser">{{ fromUser }}</span>
    </p>

    <div class="mt-4 grid gap-2">
      <AppButton v-if="marker.has_heritage" block :to="to('heritage', { slug: marker.slug })">
        <Landmark class="size-4" aria-hidden="true" />{{ t('map.exploreHeritage') }}
      </AppButton>
      <div class="grid grid-cols-2 gap-2">
        <AppButton
          :variant="marker.has_heritage ? 'secondary' : 'primary'"
          :to="to('place', { slug: marker.slug })"
          class="col-span-2"
          :class="{ 'col-span-1!': model }"
        >
          {{ t('map.details') }}<ArrowRight class="size-4" aria-hidden="true" />
        </AppButton>
        <template v-if="model">
          <AppButton v-if="modelInMap" variant="secondary" @click="emit('openModel')">
            <Box class="size-4" aria-hidden="true" />
            {{ model.is_placeholder ? t('mapUi.demoModel') : t('map.explore3d') }}
          </AppButton>
          <AppButton
            v-else
            variant="secondary"
            :to="{ ...to('place', { slug: marker.slug }), hash: '#model-3d' }"
          >
            <Box class="size-4" aria-hidden="true" />
            {{ model.is_placeholder ? t('mapUi.demoModel') : t('map.explore3d') }}
          </AppButton>
        </template>
      </div>
      <ItineraryToggle block :stop="{ kind: 'place', slug: marker.slug, name: marker.name }" />
      <p v-if="model?.is_placeholder" class="text-xs text-walnut-soft">{{ t('mapUi.demoModelNote') }}</p>
      <p v-else-if="model && provenance" class="text-xs text-walnut-soft" data-testid="model-provenance">
        {{ provenance === 'measured-scan' ? t('mapUi.measuredScan') : t('mapUi.conceptualModel') }}
      </p>
    </div>

    <section v-if="nearby.length" class="mt-5 border-t border-stone pt-3" :aria-label="t('map.nearby')">
      <h3 class="font-sans text-sm font-bold">{{ t('map.nearby') }}</h3>
      <ul class="mt-1">
        <li v-for="{ item, meters } in nearby" :key="item.slug">
          <button
            type="button"
            class="flex min-h-11 w-full items-center justify-between gap-2 rounded-md px-2 text-left hover:bg-limestone-deep"
            @click="emit('select', item.slug)"
          >
            <span class="font-medium text-erenik">{{ item.name }}</span>
            <span class="shrink-0 text-sm text-walnut-soft">{{ distanceLabel(meters) }}</span>
          </button>
        </li>
      </ul>
    </section>
  </article>
</template>
