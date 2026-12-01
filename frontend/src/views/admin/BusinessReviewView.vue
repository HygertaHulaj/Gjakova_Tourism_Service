<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import BusinessProposal from '@/components/admin/BusinessProposal.vue'
import AppButton from '@/components/ui/AppButton.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { useAsync } from '@/composables/useAsync'
import { useConfirmation } from '@/composables/useConfirmation'
import { useNotifications } from '@/composables/useNotifications'
import { adminPlacesApi } from '@/services/adminPlacesApi'
import {
  businessReviewApi,
  type ListingDetail,
  type PublicationAction,
  type ReviewAction,
  type ReviewDetail,
} from '@/services/businessReviewApi'
import { toApiError, type ApiError } from '@/services/http'
import { formatDateTime } from '@/utils/format'

const { t, locale, te } = useI18n()
const route = useRoute()
const { notify } = useNotifications()
const { confirm } = useConfirmation()
const isListing = computed(() => route.name === 'admin-business')
const id = computed(() => String(route.params.id))
const request = ref<ReviewDetail | null>(null)
const listing = ref<ListingDetail | null>(null)
const data = computed(() => (isListing.value ? listing.value : request.value))
const categories = useAsync(adminPlacesApi.categories)
const load = useAsync<ReviewDetail | ListingDetail>(
  () => (isListing.value ? businessReviewApi.listing(id.value) : businessReviewApi.detail(id.value)),
  { immediate: false },
)
const chosenVersion = ref('')
const busy = ref(false)
const error = ref<ApiError | null>(null)
const action = ref<ReviewAction | PublicationAction | ''>('')
const note = ref('')
const source = ref('')
const duration = ref<number | null>(null)
const conflict = ref(false)
const displayVersion = computed(() => request.value?.versions.find((v) => v.id === chosenVersion.value))
const contact = computed(() => displayVersion.value?.owner_contact ?? request.value?.owner_contact)
const approvedRequest = computed(
  () => data.value?.decisions.find((entry) => entry.action === 'approve')?.submission_id,
)
const approvedImage = computed(() => {
  const requestId = approvedRequest.value
  return requestId ? (asset: string) => businessReviewApi.image(requestId, asset) : undefined
})
const labels: Record<string, string> = {
  category_id: 'category',
  latitude: 'location',
  longitude: 'location',
  public_email: 'publicEmail',
  wheelchair_access: 'access',
  registration_identifier: 'registrationId',
  owner_declaration: 'declaration',
  primary_photo_id: 'mainPhoto',
}
const changed = computed(() => [
  ...new Set(
    (request.value?.changed_fields ?? []).map((key) => {
      const label = 'owner.fields.' + (labels[key] ?? key)
      return te(label) ? t(label) : t('businessReview.changed')
    }),
  ),
])

watch(
  [id, isListing],
  () => {
    request.value = listing.value = null
    chosenVersion.value = ''
    action.value = ''
    error.value = null
    void load.run()
  },
  { immediate: true },
)
watch(load.data, (value) => {
  if (value && 'proposed' in value) request.value = value
  else if (value) listing.value = value
})

watch(action, () => {
  note.value = ''
  source.value = ''
  duration.value = null
  conflict.value = false
})

async function save() {
  if (busy.value || !data.value || !action.value) return
  if (
    ['suspend', 'unpublish'].includes(action.value) &&
    !(await confirm({
      title: t('ux.confirmPublicationTitle'),
      message: t('ux.confirmPublicationBody'),
      confirmLabel: t('businessReview.action.' + action.value),
    }))
  )
    return
  busy.value = true
  error.value = null
  try {
    const body = {
      revision: data.value.revision,
      note: note.value || null,
      conflict_attested: conflict.value,
      verification_reference: source.value || null,
      visit_duration_minutes: duration.value,
    }
    if (isListing.value)
      listing.value = await businessReviewApi.publication(id.value, action.value as PublicationAction, body)
    else request.value = await businessReviewApi.review(id.value, action.value as ReviewAction, body)
    action.value = ''
    notify('success', t('businessReview.saved'))
  } catch (cause) {
    error.value = toApiError(cause)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section class="mx-auto max-w-6xl">
    <RouterLink
      :to="{ name: isListing ? 'admin-businesses' : 'admin-business-requests' }"
      class="text-erenik underline"
      >{{ t(isListing ? 'businessReview.listings' : 'businessReview.title') }}</RouterLink
    >
    <LoadingState v-if="load.loading.value" class="mt-5" />
    <ErrorState
      v-else-if="load.error.value"
      class="mt-5"
      :error="load.error.value"
      retryable
      @retry="load.run"
    />
    <template v-else-if="data">
      <header class="mt-3 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 class="text-3xl break-words">{{ data.name }}</h1>
          <p class="mt-2 text-walnut-soft">
            {{ t('businessReview.' + ('status' in data ? data.status : data.publication_status)) }}
          </p>
        </div>
        <AppButton
          v-if="request?.listing"
          variant="secondary"
          :to="{ name: 'admin-business', params: { id: request.listing.id } }"
          >{{ t('businessReview.manage') }}</AppButton
        >
      </header>
      <ErrorState
        v-if="categories.error.value"
        class="mt-4"
        :error="categories.error.value"
        retryable
        @retry="categories.run"
      />
      <div v-if="request" class="mt-5 grid gap-4 lg:grid-cols-2">
        <section class="min-w-0 rounded-xl border border-stone bg-white p-4">
          <div class="mb-3 flex flex-wrap items-center justify-between gap-3">
            <h2 class="text-xl">{{ t('businessReview.proposal') }}</h2>
            <label class="grid gap-1 text-sm"
              >{{ t('businessReview.versions') }}
              <select v-model="chosenVersion" class="min-h-11 rounded border border-stone-dark px-2">
                <option value="">{{ t('owner.currentVersion') }}</option>
                <option v-for="v in request.versions" :key="v.id" :value="v.id">
                  {{ t('ux.previousSubmission', { date: formatDateTime(v.submitted_at, locale) }) }}
                </option>
              </select>
            </label>
          </div>
          <BusinessProposal
            :draft="displayVersion?.draft ?? request.proposed"
            :categories="categories.data.value ?? []"
            :image="(asset) => businessReviewApi.image(id, asset)"
          />
        </section>
        <section class="min-w-0 rounded-xl border border-stone bg-white p-4">
          <h2 class="mb-3 text-xl">{{ t('owner.approvedDetails') }}</h2>
          <BusinessProposal
            v-if="request.approved"
            :draft="request.approved"
            :categories="categories.data.value ?? []"
            :image="approvedImage"
          />
          <p v-else>{{ t('businessReview.noApproved') }}</p>
          <p v-if="request.approved" class="mt-4 font-medium">{{ t('businessReview.changed') }}</p>
          <p v-if="request.approved" class="text-sm">
            {{ changed.join(', ') || t('businessReview.noChanges') }}
          </p>
        </section>
      </div>
      <div v-if="request" class="mt-4 grid gap-4 lg:grid-cols-2">
        <section class="rounded-xl border border-stone bg-white p-4 break-words">
          <h2 class="text-xl">{{ t('businessReview.privateEvidence') }}</h2>
          <p>
            {{ contact?.name }} · {{ contact?.email }} ·
            {{ contact?.phone }}
          </p>
          <p>
            {{ t('owner.fields.registrationId') }} ·
            {{ (displayVersion?.draft ?? request.proposed).registration_identifier || '–' }}
          </p>
          <p>
            {{
              t(
                (displayVersion?.draft ?? request.proposed).owner_declaration
                  ? 'businessReview.ownerDeclared'
                  : 'businessReview.ownerMissing',
              )
            }}
          </p>
        </section>
        <section class="rounded-xl border border-stone bg-white p-4">
          <h2 class="text-xl">{{ t('businessReview.duplicates') }}</h2>
          <p v-if="!request.duplicates.length">{{ t('businessReview.noDuplicates') }}</p>
          <ul v-else class="mt-2 space-y-2">
            <li v-for="hit in request.duplicates" :key="hit.slug ?? hit.request_id ?? hit.name">
              <RouterLink
                v-if="hit.request_id"
                class="text-erenik underline"
                :to="{ name: 'admin-business-request', params: { id: hit.request_id } }"
                >{{ hit.name }}</RouterLink
              >
              <span v-else class="font-medium">{{ hit.name }}</span>
              <span class="text-sm">
                · {{ hit.signals.map((signal) => t('businessReview.signal.' + signal)).join(', ') }}</span
              >
            </li>
          </ul>
        </section>
      </div>
      <section v-if="listing" class="mt-5 rounded-xl border border-stone bg-white p-4">
        <h2 class="mb-3 text-xl">{{ t('owner.approvedDetails') }}</h2>
        <BusinessProposal
          :draft="listing.approved"
          :categories="categories.data.value ?? []"
          :image="approvedImage"
        />
        <h3 class="mt-4 font-bold">{{ t('owner.submissionHistory') }}</h3>
        <ul class="mt-2 space-y-2">
          <li v-for="entry in listing.requests" :key="entry.id">
            <RouterLink
              class="text-erenik underline"
              :to="{ name: 'admin-business-request', params: { id: entry.id } }"
              >{{ entry.name }} · {{ t('businessReview.' + entry.status) }}</RouterLink
            >
          </li>
        </ul>
      </section>
      <section v-if="data.allowed_actions.length" class="mt-5 rounded-xl border border-stone bg-white p-4">
        <h2 class="mb-3 text-xl">{{ t('businessReview.decision') }}</h2>
        <form class="grid max-w-xl gap-3" @submit.prevent="save">
          <label class="grid gap-1"
            >{{ t('businessReview.decision') }}
            <select
              v-model="action"
              :aria-label="t('businessReview.decision')"
              required
              class="min-h-11 rounded border border-stone-dark px-2"
            >
              <option value="">{{ t('businessReview.chooseAction') }}</option>
              <option v-for="option in data.allowed_actions" :key="option" :value="option">
                {{ t('businessReview.action.' + option) }}
              </option>
            </select>
          </label>
          <label v-if="action" class="grid gap-1"
            >{{ t('businessReview.note') }}
            <textarea
              v-model="note"
              :required="['return', 'reject', 'suspend', 'unpublish', 'restore'].includes(action)"
              maxlength="2000"
              rows="3"
              class="rounded border border-stone-dark p-2"
            />
          </label>
          <template v-if="action === 'approve'">
            <label class="grid gap-1"
              >{{ t('businessReview.source')
              }}<input
                v-model="source"
                required
                maxlength="500"
                class="min-h-11 rounded border border-stone-dark px-2"
            /></label>
            <label class="grid gap-1"
              >{{ t('businessReview.duration')
              }}<input
                v-model.number="duration"
                required
                type="number"
                min="5"
                max="600"
                class="min-h-11 rounded border border-stone-dark px-2"
            /></label>
          </template>
          <label v-if="action" class="flex items-center gap-2"
            ><input v-model="conflict" type="checkbox" required />{{ t('businessReview.attest') }}</label
          >
          <AppButton type="submit" :disabled="!action" :loading="busy" class="justify-self-start">{{
            t('businessReview.saveDecision')
          }}</AppButton>
        </form>
      </section>
      <ErrorState
        v-if="error"
        :error="error"
        class="mt-4"
        :retryable="error.code === 'stale_business_revision'"
        @retry="load.run"
      />
      <section class="mt-5 rounded-xl border border-stone bg-white p-4">
        <h2 class="text-xl">{{ t('businessReview.history') }}</h2>
        <p v-if="!data.decisions.length" class="mt-2">{{ t('businessReview.empty') }}</p>
        <ul v-else class="mt-2 divide-y divide-stone">
          <li v-for="entry in data.decisions" :key="entry.id" class="grid gap-1 py-3 break-words">
            <p class="font-medium">
              {{ t('businessReview.action.' + entry.action) }} ·
              {{ t('businessReview.' + entry.publication_status) }}
            </p>
            <p class="text-sm">
              {{ formatDateTime(entry.created_at, locale) }} · {{ t('businessReview.reviewer') }}
              {{ entry.reviewer_id }}
            </p>
            <p v-if="entry.note" class="whitespace-pre-line">{{ entry.note }}</p>
            <p v-if="entry.verification_reference" class="text-sm">
              {{ t('businessReview.source') }} · {{ entry.verification_reference }}
            </p>
          </li>
        </ul>
      </section>
    </template>
  </section>
</template>
