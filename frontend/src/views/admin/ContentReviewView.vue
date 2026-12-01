<script setup lang="ts">
/**
 * Municipal sources and the review items they raised: discrepancies between documents, proposed changes to existing
 * (possibly approved) records, missing information, translations and possible duplicate photos. Imports never
 * overwrite reviewed content; staff decide here. Approvers resolve or dismiss; editors read and act in the editor.
 */
import { FileText, Image as ImageIcon } from 'lucide-vue-next'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import AppButton from '@/components/ui/AppButton.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { useAsync } from '@/composables/useAsync'
import { useNotifications } from '@/composables/useNotifications'
import { contentReviewApi, type ReviewItem } from '@/services/contentReviewApi'
import { toApiError, type ApiError } from '@/services/http'
import { useAuthStore } from '@/stores/auth'
import { formatDate } from '@/utils/format'

const { t, locale } = useI18n()
const { notify } = useNotifications()
const auth = useAuthStore()
const status = ref<ReviewItem['status'] | 'all'>('open')
const overview = useAsync(() => contentReviewApi.overview(status.value === 'all' ? undefined : status.value))
const canResolve = computed(() => auth.can('places.review'))
const notes = ref<Record<string, string>>({})
const busy = ref<string | null>(null)
const error = ref<ApiError | null>(null)

const groups = computed(() => {
  const map = new Map<string, { name: string; slug: string | null; items: ReviewItem[] }>()
  for (const item of overview.data.value?.items ?? []) {
    const key = item.place_slug ?? '—'
    const group = map.get(key) ?? {
      name: item.place_name ?? t('contentReview.general'),
      slug: item.place_slug,
      items: [],
    }
    group.items.push(item)
    map.set(key, group)
  }
  return [...map.values()]
})
const documents = computed(() => (overview.data.value?.sources ?? []).filter((s) => s.kind === 'document'))
const photos = computed(() => (overview.data.value?.sources ?? []).filter((s) => s.kind === 'photo'))

async function act(item: ReviewItem, action: 'resolve' | 'dismiss' | 'reopen') {
  if (busy.value) return
  busy.value = item.id
  error.value = null
  try {
    await contentReviewApi.act(item.id, action, notes.value[item.id]?.trim() || null)
    notify('success', t(`contentReview.done.${action}`))
    await overview.run()
  } catch (caught) {
    error.value = toApiError(caught)
  } finally {
    busy.value = null
  }
}
async function setStatus(next: typeof status.value) {
  status.value = next
  await overview.run()
}
const KIND_STYLE: Record<ReviewItem['kind'], string> = {
  discrepancy: 'bg-danger-light text-danger',
  proposal: 'bg-info-light text-info',
  missing: 'bg-ochre-light text-ochre',
  duplicate: 'bg-limestone-deep text-walnut',
  translation: 'bg-success-light text-success',
}
</script>

<template>
  <div class="space-y-6">
    <header>
      <h1 class="text-3xl">{{ t('contentReview.title') }}</h1>
      <p class="mt-1 max-w-3xl text-walnut-soft">{{ t('contentReview.lead') }}</p>
    </header>

    <ErrorState v-if="overview.error.value" :error="overview.error.value" retryable @retry="overview.run" />
    <LoadingState v-else-if="overview.loading.value && !overview.data.value" />
    <template v-else-if="overview.data.value">
      <section class="grid gap-3 sm:grid-cols-2" :aria-label="t('contentReview.sources')">
        <div class="rounded-lg bg-white p-4 ring-1 ring-stone">
          <h2 class="flex items-center gap-2 text-lg">
            <FileText class="size-5" aria-hidden="true" />{{
              t('contentReview.documents', { n: documents.length })
            }}
          </h2>
          <ul class="mt-2 space-y-1 text-sm">
            <li v-for="doc in documents" :key="doc.id">
              <span class="font-medium">{{ doc.title }}</span>
              <span class="block text-walnut-soft"
                >{{ doc.filename }} · {{ doc.received_on ? formatDate(doc.received_on, locale) : '' }}</span
              >
            </li>
          </ul>
        </div>
        <div class="rounded-lg bg-white p-4 ring-1 ring-stone">
          <h2 class="flex items-center gap-2 text-lg">
            <ImageIcon class="size-5" aria-hidden="true" />{{
              t('contentReview.photos', { n: photos.length })
            }}
          </h2>
          <p class="mt-2 text-sm">{{ t('contentReview.photosRights') }}</p>
        </div>
      </section>

      <div class="flex flex-wrap gap-2" role="group" :aria-label="t('contentReview.filter')">
        <button
          v-for="key in ['open', 'resolved', 'dismissed', 'all'] as const"
          :key="key"
          type="button"
          class="min-h-11 rounded-full border px-4"
          :class="status === key ? 'border-erenik bg-erenik text-white' : 'border-stone-dark bg-white'"
          :aria-pressed="status === key"
          @click="setStatus(key)"
        >
          {{ t('contentReview.status.' + key) }}
        </button>
      </div>
      <ErrorState v-if="error" :error="error" />
      <p v-if="!groups.length" class="rounded-lg border border-dashed border-stone-dark p-6 text-walnut-soft">
        {{ t('contentReview.empty') }}
      </p>

      <section
        v-for="group in groups"
        :key="group.slug ?? 'general'"
        class="rounded-lg bg-white p-4 ring-1 ring-stone sm:p-5"
      >
        <h2 class="text-xl">
          {{ group.name }}
          <RouterLink
            v-if="group.slug"
            :to="{ name: 'admin-places', query: { q: group.slug } }"
            class="ml-2 text-sm font-normal text-erenik underline"
            >{{ t('contentReview.openPlaces') }}</RouterLink
          >
        </h2>
        <ul class="mt-3 divide-y divide-stone">
          <li v-for="item in group.items" :key="item.id" class="py-3">
            <p class="flex flex-wrap items-center gap-2 text-sm">
              <span class="rounded px-2 py-0.5 font-semibold" :class="KIND_STYLE[item.kind]">{{
                t('contentReview.kind.' + item.kind)
              }}</span>
              <span v-if="item.field" class="text-walnut-soft">{{ item.field }}</span>
              <span class="text-walnut-soft">· {{ t('contentReview.status.' + item.status) }}</span>
            </p>
            <p class="mt-1">{{ item.message }}</p>
            <div
              v-if="item.current_value || item.proposed_value"
              class="mt-2 grid gap-2 text-sm md:grid-cols-2"
            >
              <div class="rounded-md bg-limestone p-2">
                <p class="font-semibold">{{ t('contentReview.current') }}</p>
                <p class="whitespace-pre-line">{{ item.current_value || '—' }}</p>
              </div>
              <div class="rounded-md bg-success-light p-2">
                <p class="font-semibold">{{ t('contentReview.proposed') }}</p>
                <p class="whitespace-pre-line">{{ item.proposed_value || '—' }}</p>
              </div>
            </div>
            <p v-if="item.resolution_note" class="mt-2 text-sm text-walnut-soft">
              {{ item.resolution_note }}
            </p>
            <div v-if="canResolve" class="mt-3 flex flex-wrap items-end gap-2">
              <template v-if="item.status === 'open'">
                <label class="flex min-w-0 flex-1 basis-full flex-col gap-1 text-sm sm:basis-56">
                  {{ t('contentReview.note') }}
                  <input
                    v-model="notes[item.id]"
                    maxlength="2000"
                    class="min-h-11 rounded-md border border-stone-dark px-3"
                  />
                </label>
                <AppButton :loading="busy === item.id" @click="act(item, 'resolve')">{{
                  t('contentReview.resolve')
                }}</AppButton>
                <AppButton variant="secondary" :disabled="busy !== null" @click="act(item, 'dismiss')">{{
                  t('contentReview.dismiss')
                }}</AppButton>
              </template>
              <AppButton v-else variant="quiet" :disabled="busy !== null" @click="act(item, 'reopen')">{{
                t('contentReview.reopen')
              }}</AppButton>
            </div>
          </li>
        </ul>
      </section>
    </template>
  </div>
</template>
