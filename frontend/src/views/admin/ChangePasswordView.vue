<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import AppButton from '@/components/ui/AppButton.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import TextField from '@/components/ui/TextField.vue'
import { ApiError, toApiError } from '@/services/http'
import { useAuthStore } from '@/stores/auth'

const { t } = useI18n()
const auth = useAuthStore()
const router = useRouter()

const current = ref('')
const next = ref('')
const confirm = ref('')
const submitting = ref(false)
const error = ref<ApiError | null>(null)
const required = computed(() => auth.mustChangePassword)
const mismatch = computed(() => confirm.value.length > 0 && next.value !== confirm.value)

async function submit() {
  if (submitting.value || mismatch.value) return
  submitting.value = true
  error.value = null
  try {
    await auth.changePassword(current.value, next.value)
    current.value = next.value = confirm.value = ''
    await router.replace({ name: 'admin-dashboard' })
  } catch (caught) {
    error.value = toApiError(caught)
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <h1 class="text-2xl">{{ t('admin.password.title') }}</h1>
  <p v-if="required" class="mt-2 text-walnut-soft">{{ t('admin.password.requiredIntro') }}</p>

  <ErrorState v-if="error" class="mt-6" :error="error" />
  <form class="mt-6 flex flex-col gap-4" @submit.prevent="submit">
    <TextField
      v-model="current"
      :label="t('admin.password.current')"
      type="password"
      autocomplete="current-password"
      required
    />
    <TextField
      v-model="next"
      :label="t('admin.password.new')"
      type="password"
      autocomplete="new-password"
      :hint="t('admin.password.rules')"
      required
    />
    <TextField
      v-model="confirm"
      :label="t('admin.password.confirm')"
      type="password"
      autocomplete="new-password"
      :error="mismatch ? t('admin.password.mismatch') : null"
      required
    />
    <AppButton
      type="submit"
      block
      :loading="submitting"
      :disabled="!current || !next || !confirm || mismatch"
    >
      {{ submitting ? t('admin.password.submitting') : t('admin.password.submit') }}
    </AppButton>
  </form>
</template>
