<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import AppButton from '@/components/ui/AppButton.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { useAsync } from '@/composables/useAsync'
import { toApiError, type ApiError } from '@/services/http'
import { ownerApi } from '@/services/ownerApi'
import { formatDateTime } from '@/utils/format'

const { t, locale } = useI18n()
const route = useRoute()
const router = useRouter()
const fresh = route.name === 'owner-new'
const id = String(route.params.id ?? '')
const { data, error, loading, run } = useAsync(() => ownerApi.business(id), { immediate: !fresh })
const saving = ref(false)
const saveError = ref<ApiError | null>(null)
const canPropose = computed(
  () => data.value && ['approved', 'rejected'].includes(data.value.latest?.status ?? ''),
)

async function create() {
  if (saving.value) return
  saving.value = true
  saveError.value = null
  try {
    const result = fresh ? await ownerApi.create() : await ownerApi.propose(id)
    await router.push({ name: 'owner-edit', params: { id: result.id } })
  } catch (cause) {
    saveError.value = toApiError(cause)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <section class="max-w-4xl">
    <h1 class="text-3xl">{{ fresh ? t('owner.newListing') : data?.name || t('owner.untitled') }}</h1>
    <ErrorState v-if="saveError" :error="saveError" class="mt-4" />
    <div v-if="fresh" class="mt-6 rounded-xl border border-stone bg-white p-5 sm:p-7">
      <p class="mb-4 text-walnut-soft">{{ t('owner.newIntro') }}</p>
      <AppButton :loading="saving" @click="create">{{ t('owner.createDraft') }}</AppButton>
    </div>
    <LoadingState v-else-if="loading" class="mt-6" />
    <ErrorState v-else-if="error" :error="error" retryable class="mt-6" @retry="run" />
    <template v-else-if="data">
      <div v-if="data.approved" class="mt-6 rounded-xl border border-stone bg-white p-5 sm:p-7">
        <h2 class="text-xl">{{ t('owner.approvedDetails') }}</h2>
        <p class="mt-2 font-semibold">{{ data.approved.draft.name }}</p>
        <p class="mt-1">{{ data.approved.draft.address }}</p>
        <p class="mt-3 whitespace-pre-line">
          {{ (locale === 'en' ? data.approved.draft.en : data.approved.draft.sq).description }}
        </p>
      </div>
      <AppButton v-if="canPropose" class="mt-5" :loading="saving" @click="create">{{
        t('owner.requestChange')
      }}</AppButton>
      <h2 class="mt-7 text-xl">{{ t('owner.submissionHistory') }}</h2>
      <ul class="mt-3 divide-y divide-stone rounded-xl border border-stone bg-white">
        <li
          v-for="request in data.submissions"
          :key="request.id"
          class="flex flex-wrap items-center justify-between gap-3 p-4"
        >
          <div>
            <p class="font-medium">{{ t('owner.status.' + request.status) }}</p>
            <p class="text-sm text-walnut-soft">{{ formatDateTime(request.updated_at, locale) }}</p>
          </div>
          <AppButton
            variant="secondary"
            :to="{
              name: ['draft', 'returned'].includes(request.status) ? 'owner-edit' : 'owner-submission',
              params: { id: request.id },
            }"
          >
            {{ t(['draft', 'returned'].includes(request.status) ? 'owner.edit' : 'owner.view') }}
          </AppButton>
        </li>
      </ul>
    </template>
  </section>
</template>
