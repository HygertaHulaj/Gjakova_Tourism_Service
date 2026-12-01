<script setup lang="ts">
/**
 * Browse and search published places. Filters live in the URL (?category=&q=) so results can be shared and the
 * back button works. "Show more" appends the next page.
 */
import { Search } from 'lucide-vue-next'
import { computed, ref, shallowRef, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import LocationKindFilter from '@/components/place/LocationKindFilter.vue'
import PlaceListItem from '@/components/place/PlaceListItem.vue'
import AppButton from '@/components/ui/AppButton.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { useAsync } from '@/composables/useAsync'
import { useLocaleRoute } from '@/composables/useLocaleRoute'
import { toApiError, type ApiError } from '@/services/http'
import { publicApi } from '@/services/publicApi'
import type { LocationKind, PlaceSummary } from '@/types/api'

const PAGE_SIZE = 12
const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const { locale } = useLocaleRoute()

const kind = computed(() =>
  route.query.kind === 'business' || route.query.kind === 'attraction' ? route.query.kind : undefined,
)
const category = computed(() => (typeof route.query.category === 'string' ? route.query.category : ''))
const query = computed(() => (typeof route.query.q === 'string' ? route.query.q : ''))
const searchText = ref(query.value)

const categories = useAsync(() => publicApi.categories(locale.value, kind.value))
const items = shallowRef<PlaceSummary[]>([])
const total = ref(0)
const page = ref(1)
const loading = ref(false)
const error = ref<ApiError | null>(null)
let generation = 0

async function load(reset: boolean) {
  const mine = ++generation
  loading.value = true
  error.value = null
  try {
    if (reset) {
      items.value = []
      total.value = 0
    }
    const next = reset ? 1 : page.value + 1
    const result = await publicApi.places(locale.value, {
      category: category.value || undefined,
      ...(kind.value ? { kind: kind.value } : {}),
      q: query.value || undefined,
      page: next,
      size: PAGE_SIZE,
    })
    if (mine !== generation) return
    items.value = reset ? result.items : [...items.value, ...result.items]
    total.value = result.total
    page.value = next
  } catch (caught) {
    if (mine === generation) error.value = toApiError(caught)
  } finally {
    if (mine === generation) loading.value = false
  }
}

watch([locale, category, query, kind], () => void load(true), { immediate: true })
watch([locale, kind], () => void categories.run())
watch(query, (q) => (searchText.value = q))

function setFilters(next: { category?: string; q?: string; kind?: LocationKind | '' }) {
  const merged = { category: category.value, q: query.value, kind: kind.value, ...next }
  void router.replace({
    query: Object.fromEntries(Object.entries(merged).filter(([, v]) => v)) as Record<string, string>,
  })
}

const hasFilters = computed(() => Boolean(category.value || query.value || kind.value))
const hasMore = computed(() => items.value.length < total.value)
</script>

<template>
  <div class="mx-auto max-w-6xl px-4 py-8 sm:px-6 sm:py-12">
    <h1 class="text-3xl sm:text-4xl">{{ t('explore.title') }}</h1>
    <p class="mt-2 max-w-2xl text-lg text-walnut-soft">{{ t('explore.lead') }}</p>

    <form
      role="search"
      class="mt-6 flex max-w-xl gap-2"
      @submit.prevent="setFilters({ q: searchText.trim() })"
    >
      <label for="explore-search" class="sr-only">{{ t('explore.searchLabel') }}</label>
      <input
        id="explore-search"
        v-model="searchText"
        type="search"
        :placeholder="t('explore.searchPlaceholder')"
        maxlength="100"
        class="min-h-11 min-w-0 flex-1 rounded-md border border-stone-dark bg-white px-3"
      />
      <AppButton type="submit">
        <Search class="size-4" aria-hidden="true" />
        {{ t('explore.search') }}
      </AppButton>
    </form>

    <LocationKindFilter
      class="mt-5"
      :kind="kind"
      @change="(value) => setFilters({ kind: value ?? '', category: '' })"
    />

    <nav
      v-if="categories.data.value"
      :aria-label="t('explore.filterLabel')"
      class="mt-4"
    >
      <ul class="flex flex-wrap gap-2">
        <li>
          <button
            type="button"
            class="min-h-10 rounded-full border px-3.5 text-sm whitespace-nowrap sm:min-h-11 sm:px-4 sm:text-base"
            :class="
              !category ? 'border-erenik bg-erenik text-limestone' : 'border-stone-dark hover:border-erenik'
            "
            :aria-pressed="!category"
            @click="setFilters({ category: '' })"
          >
            {{ t('explore.allCategories') }}
          </button>
        </li>
        <li v-for="c in categories.data.value.filter((c) => c.place_count > 0)" :key="c.slug">
          <button
            type="button"
            class="min-h-10 rounded-full border px-3.5 text-sm whitespace-nowrap sm:min-h-11 sm:px-4 sm:text-base"
            :class="
              category === c.slug
                ? 'border-erenik bg-erenik text-limestone'
                : 'border-stone-dark hover:border-erenik'
            "
            :aria-pressed="category === c.slug"
            @click="setFilters({ category: c.slug })"
          >
            {{ c.name }} <span class="tabular-nums opacity-75">{{ c.place_count }}</span>
          </button>
        </li>
      </ul>
    </nav>

    <p class="mt-6 text-sm text-walnut-soft" aria-live="polite">
      <template v-if="!loading || items.length">{{ t('explore.results', { n: total }, total) }}</template>
    </p>

    <ErrorState v-if="error" class="mt-4" :error="error" retryable @retry="load(items.length === 0)" />

    <ul v-if="items.length" class="mt-3 grid gap-x-10 gap-y-6 border-t border-stone pt-6 md:grid-cols-2">
      <li v-for="place in items" :key="place.slug">
        <PlaceListItem :place="place" heading-level="h2" />
      </li>
    </ul>
    <LoadingState v-if="loading" />

    <div v-if="!loading && !error && !items.length" class="mt-6">
      <p>{{ t('explore.empty') }}</p>
      <AppButton
        v-if="hasFilters"
        class="mt-4"
        variant="secondary"
        @click="setFilters({ category: '', q: '', kind: '' })"
      >
        {{ t('explore.clear') }}
      </AppButton>
    </div>

    <AppButton v-if="hasMore && !loading" class="mt-8" variant="secondary" @click="load(false)">
      {{ t('explore.more') }}
    </AppButton>
  </div>
</template>
