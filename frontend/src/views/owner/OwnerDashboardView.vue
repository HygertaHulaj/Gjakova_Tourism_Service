<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Plus, Store } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'
import AppButton from '@/components/ui/AppButton.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { useAsync } from '@/composables/useAsync'
import { toApiError, type ApiError } from '@/services/http'
import { ownerApi } from '@/services/ownerApi'
import { useOwnerAuth } from '@/stores/ownerAuth'
import { formatDateTime } from '@/utils/format'

const { t, locale } = useI18n()
const auth = useOwnerAuth()
const page = ref(1)
const { data, error, loading, run } = useAsync(() => ownerApi.list(page.value))
watch(page, () => void run())
const sending = ref(false)
const sent = ref(false)
const emailError = ref<ApiError | null>(null)
const filters = ['all', 'pending', 'corrections', 'approved'] as const
const filter = ref<(typeof filters)[number]>('all')
const filterLabels = {
  all: 'ownerAll',
  pending: 'ownerPending',
  corrections: 'ownerCorrections',
  approved: 'ownerApproved',
}
const businesses = computed(() =>
  (data.value?.items ?? []).filter(({ latest, has_approved_listing }) => {
    if (filter.value === 'pending') return latest?.status === 'submitted' || latest?.status === 'under_review'
    if (filter.value === 'corrections') return latest?.status === 'returned'
    if (filter.value === 'approved') return has_approved_listing ?? latest?.status === 'approved'
    return true
  }),
)

async function resend() {
  if (sending.value || !auth.user) return
  sending.value = true
  emailError.value = null
  try {
    await ownerApi.resend(auth.user.email)
    sent.value = true
  } catch (cause) {
    emailError.value = toApiError(cause)
  } finally {
    sending.value = false
  }
}
</script>

<template>
  <section>
    <header class="flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 class="text-3xl sm:text-4xl">{{ t('owner.dashboard') }}</h1>
        <p class="mt-2 text-walnut-soft">{{ t('owner.dashboardIntro') }}</p>
      </div>
      <AppButton :to="{ name: 'owner-new' }"
        ><Plus class="size-4" aria-hidden="true" />{{ t('owner.newListing') }}</AppButton
      >
    </header>
    <div
      v-if="auth.user && !auth.user.email_verified_at"
      class="mt-6 rounded-lg border border-stone bg-white p-4"
    >
      <p class="font-medium">{{ t('owner.verifyPrompt') }}</p>
      <AppButton variant="quiet" :loading="sending" class="mt-2" @click="resend">{{
        t('owner.auth.resend')
      }}</AppButton>
      <p v-if="sent" role="status" class="mt-2 text-erenik">{{ t('owner.auth.checkInbox') }}</p>
      <ErrorState v-if="emailError" :error="emailError" class="mt-2" />
    </div>
    <LoadingState v-if="loading" class="mt-8" />
    <ErrorState v-else-if="error" :error="error" retryable class="mt-8" @retry="run" />
    <p
      v-else-if="!data?.items.length"
      class="mt-8 rounded-xl border border-dashed border-stone-dark p-8 text-center text-walnut-soft"
    >
      {{ t('owner.noBusinesses') }}
    </p>
    <template v-else>
      <div class="mt-6 flex flex-wrap gap-2" role="group" :aria-label="t('ux.myBusinesses')">
        <AppButton
          v-for="option in filters"
          :key="option"
          :variant="filter === option ? 'primary' : 'secondary'"
          :aria-pressed="filter === option"
          @click="filter = option"
          >{{ t('ux.' + filterLabels[option]) }}</AppButton
        >
      </div>
      <p v-if="!businesses.length" class="mt-6 rounded-lg bg-white p-4" role="status">
        {{ t('ux.filteredBusinessesEmpty') }}
      </p>
      <ul v-else class="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <li v-for="item in businesses" :key="item.id" class="rounded-xl border border-stone bg-white p-5">
          <Store class="mb-3 size-6 text-erenik" aria-hidden="true" />
          <RouterLink
            :to="{ name: 'owner-listing', params: { id: item.id } }"
            class="font-serif text-xl font-bold text-erenik underline-offset-4 hover:underline"
          >
            {{ item.name || t('owner.untitled') }}
          </RouterLink>
          <p v-if="item.latest" class="mt-2 text-sm text-walnut-soft">
            {{ t('owner.status.' + item.latest.status) }} ·
            {{ formatDateTime(item.latest.updated_at, locale) }}
          </p>
          <p
            v-if="item.has_approved_listing && item.latest?.status !== 'approved'"
            class="mt-1 text-sm font-medium text-erenik"
          >
            {{ t('owner.approvedDetails') }}
          </p>
          <p v-if="item.latest?.owner_feedback" class="mt-2 line-clamp-2 break-words text-sm">
            {{ item.latest.owner_feedback }}
          </p>
          <AppButton
            v-if="item.latest?.status === 'draft' || item.latest?.status === 'returned'"
            variant="secondary"
            class="mt-4"
            :to="{ name: 'owner-edit', params: { id: item.latest.id } }"
          >
            {{ t(item.latest.status === 'returned' ? 'ux.makeCorrections' : 'ux.continueDraft') }}
          </AppButton>
          <AppButton
            v-else
            variant="secondary"
            class="mt-4"
            :to="{ name: 'owner-listing', params: { id: item.id } }"
          >
            {{ t('ux.viewListing') }}
          </AppButton>
        </li>
      </ul>
    </template>
    <div v-if="data && data.pages > 1" class="mt-4 flex items-center gap-4">
      <AppButton variant="secondary" :disabled="page <= 1 || loading" @click="page--">{{
        t('owner.previous')
      }}</AppButton>
      <span>{{ page }} / {{ data.pages }}</span>
      <AppButton variant="secondary" :disabled="page >= data.pages || loading" @click="page++">{{
        t('owner.next')
      }}</AppButton>
    </div>
  </section>
</template>
