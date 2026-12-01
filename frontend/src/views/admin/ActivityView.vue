<script setup lang="ts">
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import AppButton from '@/components/ui/AppButton.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { useAsync } from '@/composables/useAsync'
import { adminApi } from '@/services/adminApi'
import { formatDateTime } from '@/utils/format'

const { t, te, locale } = useI18n()
const page = ref(1)
const category = ref('')
const activity = useAsync(() => adminApi.audit(page.value, category.value || undefined))
watch(category, () => {
  page.value = 1
})
watch([page, category], activity.run)
const categories = ['user', 'place', 'business_submission', 'event', 'ai_provider', 'qr_code']

function actionLabel(action: string, entity: string) {
  const key = 'staffUi.actions.' + action.replaceAll('.', '_')
  const categoryKey = 'staffUi.entities.' + entity
  if (te(key)) return t(key)
  return te(categoryKey) ? t(categoryKey) : t('staffUi.otherActivity')
}
</script>

<template>
  <section class="mx-auto max-w-5xl">
    <h1 class="text-3xl">{{ t('staffUi.activity') }}</h1>
    <label class="mt-5 grid max-w-xs gap-1"
      >{{ t('staffUi.activityArea') }}
      <select v-model="category" class="min-h-11 rounded-md border border-stone-dark bg-white px-3">
        <option value="">{{ t('staffUi.allActivity') }}</option>
        <option v-for="item in categories" :key="item" :value="item">
          {{ t('staffUi.entities.' + item) }}
        </option>
      </select>
    </label>
    <LoadingState v-if="activity.loading.value" class="mt-4" />
    <ErrorState
      v-else-if="activity.error.value"
      :error="activity.error.value"
      retryable
      class="mt-4"
      @retry="activity.run"
    />
    <p v-else-if="!activity.data.value?.items.length" class="mt-4" role="status">
      {{ t('staffUi.noActivity') }}
    </p>
    <ul v-else class="mt-4 divide-y divide-stone rounded-xl border border-stone bg-white">
      <li
        v-for="entry in activity.data.value.items"
        :key="entry.id"
        class="flex flex-wrap justify-between gap-x-5 gap-y-1 p-4"
      >
        <div>
          <p class="font-semibold">{{ actionLabel(entry.action, entry.entity_type) }}</p>
          <p v-if="entry.user_email" class="break-all text-sm text-walnut-soft">{{ entry.user_email }}</p>
        </div>
        <time :datetime="entry.created_at" class="text-sm text-walnut-soft">{{
          formatDateTime(entry.created_at, locale)
        }}</time>
      </li>
    </ul>
    <div v-if="activity.data.value && activity.data.value.pages > 1" class="mt-4 flex flex-wrap gap-3">
      <AppButton variant="secondary" :disabled="page <= 1 || activity.loading.value" @click="page--">{{
        t('owner.previous')
      }}</AppButton>
      <AppButton
        variant="secondary"
        :disabled="page >= activity.data.value.pages || activity.loading.value"
        @click="page++"
        >{{ t('owner.next') }}</AppButton
      >
    </div>
  </section>
</template>
