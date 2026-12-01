<script setup lang="ts">
/** Explains a failed request in the interface language and offers a retry when available. */
import { RotateCw } from 'lucide-vue-next'
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { errorMessage, passwordProblems } from '@/i18n/errors'
import type { ApiError } from '@/services/http'
import AppButton from './AppButton.vue'

const props = defineProps<{ error: ApiError; retryable?: boolean }>()
const emit = defineEmits<{ retry: [] }>()
const { t } = useI18n()

const message = computed(() => errorMessage(props.error))
const rules = computed(() => passwordProblems(props.error))
</script>

<template>
  <div role="alert" class="border-l-4 border-danger bg-danger-light px-4 py-3">
    <p class="font-medium">{{ message }}</p>
    <ul v-if="rules.length" class="mt-1 list-disc ps-5 text-sm">
      <li v-for="rule in rules" :key="rule">{{ rule }}</li>
    </ul>
    <p v-if="error.status !== null && error.status >= 500" class="mt-1 text-sm text-walnut-soft">
      {{ t('ux.trySupport') }}
    </p>
    <AppButton v-if="retryable" variant="secondary" class="mt-3" @click="emit('retry')">
      <RotateCw class="size-4" aria-hidden="true" />
      {{ t('common.retry') }}
    </AppButton>
  </div>
</template>
