<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import AppButton from '@/components/ui/AppButton.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { useAsync } from '@/composables/useAsync'
import { adminPlacesApi } from '@/services/adminPlacesApi'
import { businessReviewApi } from '@/services/businessReviewApi'
import { formatDateTime } from '@/utils/format'

const { t, locale } = useI18n()
const route = useRoute()
const listings = computed(() => route.name === 'admin-businesses')
const status = ref('pending')
const category = ref('')
const input = ref('')
const query = ref('')
const page = ref(1)
const requests = useAsync(
  () =>
    businessReviewApi.queue({
      status: status.value || undefined,
      category: category.value || undefined,
      q: query.value || undefined,
      page: page.value,
    }),
  { immediate: false },
)
const businesses = useAsync(() => businessReviewApi.listings(page.value), { immediate: false })
const counts = useAsync(businessReviewApi.counts)
const categories = useAsync(adminPlacesApi.categories)
const results = computed(() => (listings.value ? businesses : requests))
const tabs = ['pending', 'submitted', 'under_review', 'returned', 'approved', 'rejected', 'suspended']

watch([listings, status, category, query], () => {
  page.value = 1
})
watch([listings, status, category, query, page], () => void results.value.run(), { immediate: true })
</script>

<template>
  <section class="mx-auto max-w-6xl">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <h1 class="text-3xl">{{ t(listings ? 'businessReview.listings' : 'businessReview.title') }}</h1>
      <AppButton
        variant="secondary"
        :to="{ name: listings ? 'admin-business-requests' : 'admin-businesses' }"
        >{{ t(listings ? 'businessReview.title' : 'businessReview.listings') }}</AppButton
      >
    </div>
    <div v-if="!listings" class="mt-5">
      <ErrorState v-if="counts.error.value" :error="counts.error.value" retryable @retry="counts.run" />
      <div class="flex flex-wrap gap-2">
        <template v-for="tab in tabs" :key="tab">
          <AppButton v-if="tab === 'suspended'" variant="secondary" :to="{ name: 'admin-businesses' }"
            >{{ t('businessReview.' + tab) }} · {{ counts.data.value?.[tab] ?? '–' }}</AppButton
          >
          <AppButton
            v-else
            :variant="tab === status ? 'primary' : 'secondary'"
            :aria-pressed="tab === status"
            @click="status = tab"
            >{{ t('businessReview.' + tab) }} · {{ counts.data.value?.[tab] ?? '–' }}</AppButton
          >
        </template>
      </div>
      <ErrorState
        v-if="categories.error.value"
        class="mt-4"
        :error="categories.error.value"
        retryable
        @retry="categories.run"
      />
      <form
        class="mt-5 flex flex-wrap items-end gap-3 rounded-xl border border-stone bg-white p-4"
        @submit.prevent="query = input.trim()"
      >
        <label class="grid min-w-36 flex-1 basis-full gap-1 sm:basis-auto"
          >{{ t('businessReview.search') }}
          <input
            v-model="input"
            class="min-h-11 rounded border border-stone-dark px-2"
            maxlength="100"
            type="search"
          />
        </label>
        <label class="grid gap-1"
          >{{ t('owner.fields.category') }}
          <select v-model="category" class="min-h-11 rounded border border-stone-dark px-2">
            <option value="">{{ t('businessReview.allCategories') }}</option>
            <option v-for="entry in categories.data.value" :key="entry.id" :value="entry.id">
              {{ locale === 'en' ? entry.name_en : entry.name_sq }}
            </option>
          </select>
        </label>
        <label class="grid gap-1"
          >{{ t('businessReview.status') }}
          <select v-model="status" class="min-h-11 rounded border border-stone-dark px-2">
            <option value="">{{ t('businessReview.allStatuses') }}</option>
            <option v-for="tab in tabs.slice(0, -1)" :key="tab" :value="tab">
              {{ t('businessReview.' + tab) }}
            </option>
          </select>
        </label>
        <AppButton type="submit">{{ t('businessReview.search') }}</AppButton>
      </form>
    </div>
    <LoadingState v-if="results.loading.value" class="mt-6" />
    <ErrorState
      v-else-if="results.error.value"
      class="mt-6"
      :error="results.error.value"
      retryable
      @retry="results.run"
    />
    <p
      v-else-if="!results.data.value?.items.length"
      class="mt-6 rounded-xl border border-dashed border-stone-dark bg-white p-5"
    >
      {{ t('businessReview.empty') }}
    </p>
    <ul v-else class="mt-6 divide-y divide-stone rounded-xl border border-stone bg-white">
      <template v-if="listings">
        <li
          v-for="entry in businesses.data.value?.items"
          :key="entry.id"
          class="flex flex-wrap items-center justify-between gap-3 p-4"
        >
          <div>
            <p class="font-bold">{{ entry.name }}</p>
            <p class="text-sm text-walnut-soft">{{ t('businessReview.' + entry.publication_status) }}</p>
          </div>
          <AppButton variant="secondary" :to="{ name: 'admin-business', params: { id: entry.id } }">{{
            t('businessReview.view')
          }}</AppButton>
        </li>
      </template>
      <template v-else>
        <li
          v-for="entry in requests.data.value?.items"
          :key="entry.id"
          class="flex flex-wrap items-center justify-between gap-3 p-4"
        >
          <div>
            <p class="font-bold">{{ entry.name }}</p>
            <p class="text-sm text-walnut-soft">
              {{ t('businessReview.' + entry.status)
              }}<template v-if="entry.submitted_at">
                · {{ formatDateTime(entry.submitted_at, locale) }}</template
              >
            </p>
          </div>
          <AppButton variant="secondary" :to="{ name: 'admin-business-request', params: { id: entry.id } }">{{
            t('businessReview.view')
          }}</AppButton>
        </li>
      </template>
    </ul>
    <div v-if="(results.data.value?.pages ?? 0) > 1" class="mt-4 flex items-center gap-3">
      <AppButton variant="secondary" :disabled="page <= 1 || results.loading.value" @click="page--">{{
        t('owner.previous')
      }}</AppButton>
      <span>{{ page }} / {{ results.data.value?.pages }}</span>
      <AppButton
        variant="secondary"
        :disabled="page >= (results.data.value?.pages ?? 0) || results.loading.value"
        @click="page++"
        >{{ t('owner.next') }}</AppButton
      >
    </div>
  </section>
</template>
