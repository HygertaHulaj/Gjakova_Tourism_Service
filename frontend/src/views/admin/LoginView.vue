<script setup lang="ts">
import { ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import AppButton from '@/components/ui/AppButton.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import TextField from '@/components/ui/TextField.vue'
import { currentLocale } from '@/i18n'
import { safeRedirect } from '@/router/guards'
import { ApiError, toApiError } from '@/services/http'
import { useAuthStore } from '@/stores/auth'

const { t } = useI18n()
const auth = useAuthStore()
const router = useRouter()
const route = useRoute()

const email = ref('')
const password = ref('')
const submitting = ref(false)
// A session that ended elsewhere (idle timeout) is explained here instead of failing silently.
const error = ref<ApiError | null>(
  auth.endedReason ? new ApiError(auth.endedReason, auth.endedReason, 401) : null,
)

async function submit() {
  if (submitting.value) return
  submitting.value = true
  error.value = null
  try {
    await auth.login(email.value, password.value)
    password.value = ''
    const next = auth.mustChangePassword
      ? '/admin/password'
      : (safeRedirect(route.query.redirect) ?? '/admin')
    await router.replace(next)
  } catch (caught) {
    error.value = toApiError(caught)
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <h1 class="text-2xl">{{ t('admin.signIn.title') }}</h1>
  <p class="mt-2 text-walnut-soft">{{ t('admin.signIn.intro') }}</p>

  <ErrorState v-if="error" class="mt-6" :error="error" />

  <form class="mt-6 flex flex-col gap-4" @submit.prevent="submit">
    <TextField
      v-model="email"
      :label="t('admin.signIn.email')"
      type="email"
      autocomplete="username"
      required
    />
    <TextField
      v-model="password"
      :label="t('admin.signIn.password')"
      type="password"
      autocomplete="current-password"
      required
    />
    <AppButton type="submit" block :loading="submitting" :disabled="!email || !password">
      {{ submitting ? t('admin.signIn.submitting') : t('admin.signIn.submit') }}
    </AppButton>
  </form>

  <RouterLink
    :to="`/${currentLocale()}`"
    class="mt-6 inline-block text-sm text-erenik underline underline-offset-4"
  >
    {{ t('admin.signIn.backToSite') }}
  </RouterLink>
</template>
