<script setup lang="ts">
/** One place in a list: small photo (or category icon), name, short description, visit facts. */
import { Accessibility, Box, Clock } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'
import DemoBadge from '@/components/ui/DemoBadge.vue'
import { useLocaleRoute } from '@/composables/useLocaleRoute'
import type { PlaceSummary } from '@/types/api'
import PlaceImage from './PlaceImage.vue'

defineProps<{ place: PlaceSummary; headingLevel?: 'h2' | 'h3' }>()
const { t } = useI18n()
const { to } = useLocaleRoute()
</script>

<template>
  <article class="flex gap-4">
    <RouterLink
      :to="to('place', { slug: place.slug })"
      class="block size-24 shrink-0 overflow-hidden rounded-md sm:size-28"
      tabindex="-1"
      aria-hidden="true"
    >
      <PlaceImage v-if="place.image" :image="place.image" sizes="112px" class="size-full" />
      <span
        v-else
        class="flex size-full items-center justify-center bg-erenik-light font-serif text-3xl text-erenik"
      >
        {{ place.name.replace('[DEMO] ', '').charAt(0) }}
      </span>
    </RouterLink>
    <div class="min-w-0">
      <p class="flex flex-wrap items-center gap-2 text-sm text-walnut-soft">
        {{ place.category.name }}
        <span v-if="place.kind === 'business'" class="rounded bg-erenik-light px-2 py-0.5 text-erenik">{{
          t('locations.businessLabel')
        }}</span>
        <DemoBadge v-if="place.is_demo" />
      </p>
      <component :is="headingLevel ?? 'h3'" class="mt-0.5 font-serif text-xl font-bold">
        <RouterLink :to="to('place', { slug: place.slug })" class="hover:text-erenik hover:underline">
          {{ place.name }}
        </RouterLink>
      </component>
      <p class="mt-1 line-clamp-2 text-walnut-soft">{{ place.short_description }}</p>
      <p class="mt-1.5 flex flex-wrap gap-x-4 gap-y-1 text-sm">
        <span class="inline-flex items-center gap-1">
          <Clock class="size-4 text-erenik" aria-hidden="true" />
          {{ t('common.minutes', { n: place.visit_duration_minutes }) }}
        </span>
        <span v-if="place.is_free">{{ t('common.free') }}</span>
        <span v-if="place.has_model_3d" class="inline-flex items-center gap-1">
          <Box class="size-4 text-erenik" aria-hidden="true" />
          {{ t('model3d.badge') }}
        </span>
        <span v-if="place.wheelchair_access === 'yes'" class="inline-flex items-center gap-1">
          <Accessibility class="size-4 text-erenik" aria-hidden="true" />
          {{ t('wheelchair.yes') }}
        </span>
      </p>
    </div>
  </article>
</template>
