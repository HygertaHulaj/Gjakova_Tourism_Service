<script setup lang="ts">
/** Published official tours. An honest empty state while the Municipality is still reviewing them. */
import { Clock, Route } from 'lucide-vue-next'
import { watch } from 'vue'
import { useI18n } from 'vue-i18n'
import AppButton from '@/components/ui/AppButton.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import { useAsync } from '@/composables/useAsync'
import { useLocaleRoute } from '@/composables/useLocaleRoute'
import { toursApi } from '@/services/toursApi'

const { t } = useI18n()
const { locale, to } = useLocaleRoute()
const tours = useAsync(() => toursApi.list(locale.value))
watch(locale, () => void tours.run())
</script>

<template>
  <div class="mx-auto max-w-5xl px-4 py-6 sm:px-6 sm:py-10">
    <h1 class="text-3xl sm:text-4xl">{{ t('tours.title') }}</h1>
    <p class="mt-2 max-w-2xl text-lg text-walnut-soft">{{ t('tours.lead') }}</p>

    <ErrorState
      v-if="tours.error.value"
      class="mt-6"
      :error="tours.error.value"
      retryable
      @retry="tours.run"
    />
    <ul
      v-else-if="tours.loading.value && !tours.data.value"
      class="mt-6 grid gap-4 md:grid-cols-2"
      aria-busy="true"
    >
      <li
        v-for="i in 2"
        :key="i"
        class="h-44 animate-pulse rounded-[var(--sn-radius-card)] bg-limestone-deep"
      />
    </ul>
    <p
      v-else-if="!tours.data.value?.length"
      class="mt-6 rounded-[var(--sn-radius-card)] border border-dashed border-stone-dark p-6 text-walnut-soft"
    >
      {{ t('tours.empty') }}
    </p>
    <ul v-else class="mt-6 grid gap-4 md:grid-cols-2">
      <li
        v-for="item in tours.data.value"
        :key="item.slug"
        class="flex flex-col rounded-[var(--sn-radius-card)] bg-white p-5 ring-1 ring-stone"
      >
        <p class="text-sm font-semibold tracking-wide text-ochre uppercase">{{ t('tours.kicker') }}</p>
        <h2 class="mt-1 text-2xl">
          <RouterLink :to="to('tour', { slug: item.slug })" class="hover:underline">{{
            item.title
          }}</RouterLink>
        </h2>
        <p class="mt-2 text-walnut-soft">{{ item.summary }}</p>
        <p class="mt-3 flex flex-wrap gap-x-4 text-sm">
          <span v-if="item.min_minutes" class="inline-flex items-center gap-1">
            <Clock class="size-4 text-erenik" aria-hidden="true" />
            {{
              item.max_minutes && item.max_minutes !== item.min_minutes
                ? t('tours.durationRange', { min: item.min_minutes, max: item.max_minutes })
                : t('common.minutes', { n: item.min_minutes })
            }}
          </span>
          <span>{{ t('tours.stopsCount', { n: item.stops }, item.stops) }}</span>
        </p>
        <AppButton class="mt-auto self-start" :to="to('tour', { slug: item.slug })">
          <Route class="size-4" aria-hidden="true" />{{ t('tours.view') }}
        </AppButton>
      </li>
    </ul>
  </div>
</template>
