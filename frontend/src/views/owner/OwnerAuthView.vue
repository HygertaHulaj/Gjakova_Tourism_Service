<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import AppButton from '@/components/ui/AppButton.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import TextField from '@/components/ui/TextField.vue'
import { toApiError, type ApiError } from '@/services/http'
import { ownerApi } from '@/services/ownerApi'
import { useOwnerAuth } from '@/stores/ownerAuth'

type Mode = 'login' | 'register' | 'verify' | 'forgot' | 'reset'
const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const auth = useOwnerAuth()
const mode = computed(() => String(route.name).replace('owner-', '') as Mode)
const email = ref('')
const name = ref('')
const password = ref('')
const token = ref('')
const busy = ref(false)
const success = ref('')
const error = ref<ApiError | null>(null)
const feedback = computed(
  () => success.value || (mode.value === 'reset' && !token.value ? 'missingLink' : ''),
)
const needsEmail = computed(
  () => ['login', 'register', 'forgot'].includes(mode.value) || (mode.value === 'verify' && !token.value),
)
const needsPassword = computed(() => ['login', 'register', 'reset'].includes(mode.value))

watch(
  () => route.hash,
  (hash) => {
    if (mode.value !== 'verify' && mode.value !== 'reset') return
    const secret = new URLSearchParams(hash.slice(1)).get('token')
    if (secret && /^[A-Za-z0-9_-]{43}$/.test(secret)) token.value = secret
    if (hash) void router.replace({ hash: '' })
  },
  { immediate: true },
)

async function submit() {
  if (busy.value) return
  error.value = null
  busy.value = true
  try {
    switch (mode.value) {
      case 'login':
        await auth.login(email.value, password.value)
        await router.push({ name: 'owner-dashboard' })
        break
      case 'register':
        await ownerApi.register(email.value, name.value, password.value)
        success.value = 'checkInbox'
        break
      case 'verify':
        if (token.value) {
          await ownerApi.verify(token.value)
          token.value = ''
          if (auth.user) await auth.ensure(true)
          success.value = 'verified'
        } else {
          await ownerApi.resend(email.value)
          success.value = 'checkInbox'
        }
        break
      case 'forgot':
        await ownerApi.forgot(email.value)
        success.value = 'checkInbox'
        break
      case 'reset':
        if (!token.value) return
        await ownerApi.reset(token.value, password.value)
        token.value = ''
        success.value = 'passwordUpdated'
        break
    }
    password.value = ''
  } catch (caught) {
    error.value = toApiError(caught)
  } finally {
    busy.value = false
  }
}

const linkClass = 'font-medium text-erenik underline underline-offset-4'
</script>

<template>
  <section
    class="mx-auto mt-4 max-w-lg rounded-xl border border-stone bg-white px-5 py-7 shadow-sm sm:px-8 sm:py-9"
  >
    <h1 class="text-3xl">{{ t('owner.auth.' + mode) }}</h1>
    <p class="mt-2 text-walnut-soft">{{ t('owner.auth.' + mode + 'Intro') }}</p>
    <ErrorState v-if="error" :error="error" class="mt-5" />
    <p
      v-if="feedback"
      role="status"
      class="mt-5 rounded-md border border-stone bg-limestone px-4 py-3 text-erenik"
    >
      {{ t('owner.auth.' + feedback) }}
    </p>
    <form v-else class="mt-6 grid gap-4" @submit.prevent="submit">
      <TextField
        v-if="mode === 'register'"
        v-model="name"
        :label="t('owner.fields.fullName')"
        autocomplete="name"
        required
      />
      <TextField
        v-if="needsEmail"
        v-model="email"
        :label="t('owner.fields.email')"
        type="email"
        autocomplete="username"
        required
      />
      <TextField
        v-if="needsPassword"
        v-model="password"
        :label="t('owner.fields.password')"
        type="password"
        :autocomplete="mode === 'login' ? 'current-password' : 'new-password'"
        :hint="mode === 'login' ? undefined : t('owner.auth.passwordHint')"
        required
      />
      <AppButton type="submit" :loading="busy" block>
        {{ t('owner.auth.' + (mode === 'verify' && !token ? 'resend' : mode + 'Action')) }}
      </AppButton>
    </form>
    <div class="mt-6 flex flex-wrap gap-x-5 gap-y-3 text-sm">
      <RouterLink v-if="mode !== 'login'" :to="{ name: 'owner-login' }" :class="linkClass">{{
        t('owner.auth.loginAction')
      }}</RouterLink>
      <RouterLink v-if="mode === 'login'" :to="{ name: 'owner-register' }" :class="linkClass">{{
        t('owner.auth.register')
      }}</RouterLink>
      <RouterLink
        v-if="mode === 'login' || mode === 'reset'"
        :to="{ name: 'owner-forgot' }"
        :class="linkClass"
        >{{ t('owner.auth.forgot') }}</RouterLink
      >
      <RouterLink
        v-if="mode === 'login' || mode === 'register'"
        :to="{ name: 'owner-verify' }"
        :class="linkClass"
        >{{ t('owner.auth.resend') }}</RouterLink
      >
    </div>
  </section>
</template>
