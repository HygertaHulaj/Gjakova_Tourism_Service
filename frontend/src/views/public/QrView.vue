<script setup lang="ts">
/**
 * Where a scanned QR code lands: /q/<code>. Language-neutral (the sign is the same for everyone); the visitor is
 * sent to the place page in their preferred language. A code that is switched off, unknown, or points to a
 * place that is not public shows a friendly page instead: a printed sign must never look broken.
 */
import { onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import AppButton from '@/components/ui/AppButton.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { currentLocale } from '@/i18n'
import { toApiError, type ApiError } from '@/services/http'
import { qrApi } from '@/services/qrApi'

type Outcome = 'loading' | 'inactive' | 'unavailable' | 'unknown' | 'error'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const outcome = ref<Outcome>('loading')
const error = ref<ApiError | null>(null)

async function open() {
  outcome.value = 'loading'
  try {
    const result = await qrApi.resolve(String(route.params.code))
    if (result.status === 'active' && result.place_slug) {
      // replace: the back button should not bounce the visitor through this page again
      await router.replace({ name: 'place', params: { locale: currentLocale(), slug: result.place_slug } })
      return
    }
    outcome.value = result.status === 'inactive' ? 'inactive' : 'unavailable'
  } catch (caught) {
    error.value = toApiError(caught)
    outcome.value = error.value.status === 404 || error.value.status === 422 ? 'unknown' : 'error'
  }
}

onMounted(open)
</script>

<template>
  <section class="mx-auto max-w-2xl px-4 py-14 sm:px-6">
    <LoadingState v-if="outcome === 'loading'" :label="t('qr.opening')" />

    <ErrorState v-else-if="outcome === 'error' && error" :error="error" retryable @retry="open" />

    <template v-else>
      <h1 class="text-3xl">{{ t(`qr.${outcome}Title`) }}</h1>
      <p class="mt-3 text-lg text-walnut-soft">{{ t(`qr.${outcome}Text`) }}</p>
      <div class="mt-8 flex flex-col gap-3 sm:flex-row">
        <AppButton :to="{ name: 'explore', params: { locale: currentLocale() } }">{{
          t('qr.explore')
        }}</AppButton>
        <AppButton variant="secondary" :to="{ name: 'map', params: { locale: currentLocale() } }">
          {{ t('qr.map') }}
        </AppButton>
      </div>
    </template>
  </section>
</template>
