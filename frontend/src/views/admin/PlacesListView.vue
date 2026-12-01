<script setup lang="ts">
import { ImageOff, Plus, Search } from 'lucide-vue-next'
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import StatusBadge from '@/components/admin/StatusBadge.vue'
import AppButton from '@/components/ui/AppButton.vue'
import DemoBadge from '@/components/ui/DemoBadge.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { useAsync } from '@/composables/useAsync'
import { adminPlacesApi } from '@/services/adminPlacesApi'
import { useAuthStore } from '@/stores/auth'
import type { ContentStatus } from '@/types/api'
import { formatDateTime } from '@/utils/format'

const STATUSES: ContentStatus[] = ['draft', 'in_review', 'published', 'archived']
const { t, locale } = useI18n()
const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const status = computed(() =>
  STATUSES.includes(route.query.status as ContentStatus) ? (route.query.status as ContentStatus) : undefined,
)
const q = computed(() => (typeof route.query.q === 'string' ? route.query.q : ''))
const page = computed(() => Number(route.query.page) || 1)
const search = ref(q.value)

const places = useAsync(() =>
  adminPlacesApi.list({ status: status.value, q: q.value || undefined, page: page.value }),
)
watch([status, q, page], () => void places.run())

function go(next: { status?: ContentStatus; q?: string; page?: number }) {
  const merged = { status: status.value, q: q.value, page: undefined as number | undefined, ...next }
  void router.replace({
    query: Object.fromEntries(Object.entries(merged).filter(([, v]) => v)) as Record<string, string>,
  })
}
</script>

<template>
  <div class="max-w-5xl">
    <div class="flex flex-wrap items-center justify-between gap-4">
      <h1 class="text-3xl">{{ t('admin.places.title') }}</h1>
      <AppButton v-if="auth.can('places.edit')" :to="{ name: 'admin-place-new' }">
        <Plus class="size-4" aria-hidden="true" />
        {{ t('admin.places.new') }}
      </AppButton>
    </div>

    <div class="mt-6 flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
      <nav aria-label="Status" class="-mx-4 overflow-x-auto px-4">
        <ul class="flex gap-1 border-b border-stone">
          <li v-for="s in [undefined, ...STATUSES]" :key="s ?? 'all'">
            <button
              type="button"
              class="-mb-px min-h-11 border-b-2 px-3 whitespace-nowrap"
              :class="
                status === s ? 'border-erenik font-medium text-erenik' : 'border-transparent text-walnut-soft'
              "
              :aria-pressed="status === s"
              @click="go({ status: s })"
            >
              {{ s ? t(`admin.status.${s}`) : t('admin.places.all') }}
            </button>
          </li>
        </ul>
      </nav>
      <form role="search" class="flex gap-2" @submit.prevent="go({ q: search.trim() })">
        <label for="places-search" class="sr-only">{{ t('admin.places.search') }}</label>
        <input
          id="places-search"
          v-model="search"
          type="search"
          :placeholder="t('admin.places.search')"
          class="min-h-11 w-full rounded-md border border-stone-dark bg-white px-3 lg:w-64"
        />
        <AppButton type="submit" variant="secondary" :aria-label="t('explore.search')">
          <Search class="size-4" aria-hidden="true" />
        </AppButton>
      </form>
    </div>

    <LoadingState v-if="places.loading.value && !places.data.value" />
    <ErrorState
      v-else-if="places.error.value"
      class="mt-6"
      :error="places.error.value"
      retryable
      @retry="places.run"
    />
    <p v-else-if="!places.data.value?.items.length" class="mt-8 text-walnut-soft">
      {{ t('admin.places.empty') }}
    </p>

    <ul v-else class="mt-6 divide-y divide-stone border-y border-stone">
      <li v-for="place in places.data.value.items" :key="place.id">
        <RouterLink
          :to="{ name: 'admin-place', params: { id: place.id } }"
          class="flex flex-wrap items-center gap-x-4 gap-y-1 py-3 hover:bg-limestone-deep sm:flex-nowrap"
        >
          <span class="w-full min-w-0 sm:w-auto sm:flex-1">
            <span class="block font-medium text-erenik">{{ place.name }}</span>
          </span>
          <DemoBadge v-if="place.is_demo" />
          <span v-if="!place.has_photo" class="inline-flex items-center gap-1 text-sm text-walnut-soft">
            <ImageOff class="size-4" aria-hidden="true" /> {{ t('admin.places.noPhoto') }}
          </span>
          <StatusBadge :status="place.status" />
          <span class="w-full text-sm text-walnut-soft sm:w-44 sm:text-right">
            {{ t('admin.places.updated', { date: formatDateTime(place.updated_at, locale) }) }}
          </span>
        </RouterLink>
      </li>
    </ul>

    <div v-if="places.data.value && places.data.value.pages > 1" class="mt-6 flex gap-2">
      <AppButton variant="secondary" :disabled="page <= 1" @click="go({ page: page - 1 })">‹</AppButton>
      <span class="flex items-center px-2 tabular-nums">{{ page }} / {{ places.data.value.pages }}</span>
      <AppButton
        variant="secondary"
        :disabled="page >= places.data.value.pages"
        @click="go({ page: page + 1 })"
        >›</AppButton
      >
    </div>
  </div>
</template>
