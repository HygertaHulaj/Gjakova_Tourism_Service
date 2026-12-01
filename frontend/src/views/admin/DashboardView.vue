<script setup lang="ts">
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import AppButton from '@/components/ui/AppButton.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { useAsync } from '@/composables/useAsync'
import { useLocaleRoute } from '@/composables/useLocaleRoute'
import { adminPlacesApi } from '@/services/adminPlacesApi'
import { businessReviewApi } from '@/services/businessReviewApi'
import { eventsApi } from '@/services/eventsApi'
import { useAuthStore } from '@/stores/auth'

const { t, te, locale } = useI18n()
const { to } = useLocaleRoute()
const auth = useAuthStore()
const reviewPlaces = auth.can('places.review')
const reviewBusinesses = auth.can('businesses.review')
const reviewEvents = auth.can('events.review')
const canOpenPlaces = reviewPlaces || auth.can('places.edit') || auth.can('media.manage')
const places = useAsync(async () => (await adminPlacesApi.list({ status: 'in_review', size: 1 })).total, {
  immediate: reviewPlaces,
})
const published = useAsync(async () => (await adminPlacesApi.list({ status: 'published', size: 1 })).total, {
  immediate: canOpenPlaces,
})
const businesses = useAsync(async () => (await businessReviewApi.counts()).pending, {
  immediate: reviewBusinesses,
})
const events = useAsync(
  async () => {
    const [submitted, reviewing] = await Promise.all([
      eventsApi.queue(1, { status: 'submitted' }),
      eventsApi.queue(1, { status: 'under_review' }),
    ])
    return [...submitted, ...reviewing].slice(0, 4)
  },
  { immediate: reviewEvents },
)
const cards = computed(() =>
  [
    {
      active: reviewPlaces,
      label: 'ux.placesReview',
      source: places,
      to: { name: 'admin-places', query: { status: 'in_review' } },
    },
    {
      active: reviewBusinesses,
      label: 'ux.businessReview',
      source: businesses,
      to: { name: 'admin-business-requests' },
    },
    {
      active: canOpenPlaces,
      label: 'ux.publishedPlaces',
      source: published,
      to: { name: 'admin-places', query: { status: 'published' } },
    },
  ].filter((item) => item.active),
)
</script>

<template>
  <div v-if="auth.user" class="max-w-6xl">
    <h1 class="text-3xl">{{ t('admin.dashboard.welcome', { name: auth.user.full_name }) }}</h1>
    <section v-if="cards.length || reviewEvents" class="mt-7" aria-labelledby="review-queues">
      <h2 id="review-queues" class="text-2xl">{{ t('ux.reviewQueues') }}</h2>
      <div class="mt-3 grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <article v-for="card in cards" :key="card.label" class="rounded-xl border border-stone bg-white p-5">
          <h3 class="text-lg">
            <RouterLink :to="card.to" class="text-erenik underline">{{ t(card.label) }}</RouterLink>
          </h3>
          <LoadingState v-if="card.source.loading.value" class="mt-2" />
          <ErrorState
            v-else-if="card.source.error.value"
            :error="card.source.error.value"
            retryable
            @retry="card.source.run"
          />
          <p v-else-if="card.source.data.value != null" class="mt-2 text-3xl tabular-nums">
            {{ card.source.data.value }}
          </p>
        </article>
        <article v-if="reviewEvents" class="rounded-xl border border-stone bg-white p-5">
          <h3 class="text-lg">
            <RouterLink
              :to="{ name: 'admin-events', query: { status: 'submitted' } }"
              class="text-erenik underline"
              >{{ t('ux.eventsReview') }}</RouterLink
            >
          </h3>
          <LoadingState v-if="events.loading.value" class="mt-2" />
          <ErrorState
            v-else-if="events.error.value"
            :error="events.error.value"
            retryable
            @retry="events.run"
          />
          <ul v-else-if="events.data.value?.length" class="mt-2 space-y-2">
            <li v-for="event in events.data.value" :key="event.id">
              <RouterLink
                class="text-erenik underline"
                :to="{ name: 'admin-event', params: { id: event.id } }"
              >
                {{ event.titles[locale === 'sq' ? 'sq' : 'en'] || event.titles.sq || event.titles.en }}
              </RouterLink>
              <span class="ms-2 text-sm text-walnut-soft">{{ t('events.status.' + event.status) }}</span>
            </li>
          </ul>
          <p v-else class="mt-2 text-sm text-walnut-soft">{{ t('events.emptyQueue') }}</p>
        </article>
      </div>
    </section>
    <section class="mt-7" aria-labelledby="common-actions">
      <h2 id="common-actions" class="text-2xl">{{ t('ux.commonActions') }}</h2>
      <div class="mt-3 flex flex-wrap gap-3">
        <AppButton v-if="auth.can('places.edit')" :to="{ name: 'admin-place-new' }">{{
          t('ux.newPlace')
        }}</AppButton>
        <AppButton v-if="auth.can('events.edit')" :to="{ name: 'admin-event-new' }">{{
          t('events.new')
        }}</AppButton>
        <AppButton v-if="auth.can('qr.manage')" variant="secondary" :to="{ name: 'admin-qr' }">{{
          t('admin.nav.qr')
        }}</AppButton>
        <AppButton v-if="auth.can('users.manage')" variant="secondary" :to="{ name: 'admin-staff' }">{{
          t('staffUi.accounts')
        }}</AppButton>
        <AppButton v-if="auth.can('audit.read')" variant="secondary" :to="{ name: 'admin-activity' }">{{
          t('staffUi.activity')
        }}</AppButton>
        <AppButton variant="secondary" :to="to('events')">{{ t('ux.publicEvents') }}</AppButton>
      </div>
    </section>
    <details v-if="auth.user.roles.length" class="mt-7 rounded-lg border border-stone bg-white p-4">
      <summary class="cursor-pointer font-medium">{{ t('admin.dashboard.rolesTitle') }}</summary>
      <p class="mt-3">{{ auth.user.roles.map((role) => t('admin.roles.' + role)).join(', ') }}</p>
      <ul class="mt-2 list-disc ps-5 text-sm text-walnut-soft">
        <li
          v-for="key in auth.user.permissions
            .map((permission) => 'admin.permissions.' + permission.replaceAll('.', '_'))
            .filter((key) => te(key))"
          :key="key"
        >
          {{ t(key) }}
        </li>
      </ul>
    </details>
  </div>
</template>
