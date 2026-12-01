<script setup lang="ts">
import { computed, defineAsyncComponent, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import type { CategoryOption } from '@/types/api'
import type { BusinessDraft } from '@/types/owner'

const props = defineProps<{
  draft: BusinessDraft
  categories: CategoryOption[]
  image?: (id: string) => string
}>()
const { t, locale } = useI18n()
const LeafletMap = defineAsyncComponent(() => import('@/components/map/LeafletMap.vue'))
const showMap = ref(false)
watch(
  () => props.draft,
  () => {
    showMap.value = false
  },
)
const category = computed(() => props.categories.find((item) => item.id === props.draft.category_id))
const marker = computed(() => {
  const { latitude, longitude, name } = props.draft
  if (latitude === null || longitude === null) return []
  return [
    {
      slug: 'business-review',
      name,
      latitude,
      longitude,
      category: { slug: 'business', name },
      short_description: '',
      is_demo: false,
      thumbnail: null,
      thumbnail_alt: '',
      category_icon: null,
      visit_duration_minutes: 0,
      is_free: false,
      wheelchair_access: props.draft.wheelchair_access,
    },
  ]
})
</script>

<template>
  <div class="grid min-w-0 gap-3 break-words">
    <h3 class="font-serif text-xl font-bold">{{ draft.name }}</h3>
    <p>{{ locale === 'en' ? category?.name_en : category?.name_sq }} · {{ draft.address }}</p>
    <p>
      {{ draft.phone }} · {{ draft.public_email
      }}<template v-if="draft.website"> · {{ draft.website }}</template>
    </p>
    <div v-if="marker.length">
      <button
        type="button"
        class="text-erenik underline"
        :aria-expanded="showMap"
        @click="showMap = !showMap"
      >
        {{ t(showMap ? 'owner.hideMap' : 'owner.openMap') }}
      </button>
      <div v-if="showMap" class="relative isolate mt-2 h-60 overflow-hidden rounded-lg">
        <LeafletMap
          :markers="marker"
          selected="business-review"
          :user="null"
          :label="t('owner.fields.location')"
          you-are-here=""
        />
      </div>
    </div>
    <section
      v-for="language in ['sq', 'en'] as const"
      :key="language"
      class="rounded border border-stone p-3"
    >
      <h4 class="font-bold">{{ t('owner.fields.' + language) }}</h4>
      <p class="mt-1 font-medium">{{ draft[language].short_description }}</p>
      <p class="whitespace-pre-line">{{ draft[language].description }}</p>
      <p v-if="draft[language].accessibility" class="mt-2">
        {{ t('owner.fields.accessibilityNotes') }} · {{ draft[language].accessibility }}
      </p>
      <p v-if="draft[language].services">{{ t('owner.fields.services') }} · {{ draft[language].services }}</p>
      <p v-if="draft[language].price_notes">
        {{ t('owner.fields.priceNotes') }} · {{ draft[language].price_notes }}
      </p>
    </section>
    <p>{{ t('owner.fields.access') }} · {{ t('owner.access.' + draft.wheelchair_access) }}</p>
    <div>
      <h4 class="font-bold">{{ t('owner.fields.hours') }}</h4>
      <p>{{ t('hoursMode.' + draft.hours.mode) }}</p>
      <ul class="text-sm">
        <li v-for="(slot, index) in draft.hours.weekly" :key="index">
          {{ t('weekdays.' + slot.weekday) }} · {{ slot.opens_at.slice(0, 5) }}–{{ slot.closes_at.slice(0, 5)
          }}<template v-if="slot.valid_from || slot.valid_to">
            · {{ slot.valid_from }}–{{ slot.valid_to }}</template
          >
        </li>
        <li v-for="slot in draft.hours.exceptions" :key="slot.date">
          {{ slot.date }} ·
          {{
            slot.is_closed
              ? t('admin.editor.hours.closedAllDay')
              : (slot.opens_at ?? '').slice(0, 5) + '–' + (slot.closes_at ?? '').slice(0, 5)
          }}
          {{ slot.note }}
        </li>
      </ul>
    </div>
    <ul v-if="draft.photos.length" class="grid gap-3 sm:grid-cols-2">
      <li v-for="photo in draft.photos" :key="photo.id" class="rounded border border-stone p-2">
        <img
          v-if="image"
          :src="image(photo.id)"
          :alt="draft.name"
          class="aspect-video w-full rounded object-cover"
          loading="lazy"
        />
        <p>
          {{ photo.credit
          }}<template v-if="photo.id === draft.primary_photo_id">
            · {{ t('owner.fields.mainPhoto') }}</template
          >
        </p>
        <p class="text-sm">
          {{ t(photo.rights_confirmed ? 'businessReview.rightsConfirmed' : 'businessReview.rightsMissing') }}
        </p>
      </li>
    </ul>
  </div>
</template>
