<script setup lang="ts">
import { Store, UserRound } from 'lucide-vue-next'
import { ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import AppButton from '@/components/ui/AppButton.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import { useNotifications } from '@/composables/useNotifications'
import { toApiError, type ApiError } from '@/services/http'
import { useOwnerAuth } from '@/stores/ownerAuth'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const auth = useOwnerAuth()
const error = ref<ApiError | null>(null)
const signingOut = ref(false)
const { notify } = useNotifications()

watch(
  () => auth.user,
  (current, previous) => {
    if (!current && previous && !signingOut.value && route.meta.requiresOwner) {
      notify('warning', t('ux.sessionExpired'))
      void router.push({ name: 'owner-login' })
    }
  },
)

async function logout() {
  if (signingOut.value) return
  signingOut.value = true
  error.value = null
  try {
    await auth.logout()
    await router.push({ name: 'owner-login' })
  } catch (caught) {
    error.value = toApiError(caught)
  } finally {
    signingOut.value = false
  }
}
</script>

<template>
  <div class="content-shell pt-6 sm:pt-9">
    <nav
      v-if="auth.user"
      :aria-label="t('owner.title')"
      class="work-surface mb-6 flex flex-wrap items-center gap-1 p-1.5 text-sm sm:mb-8"
    >
      <RouterLink
        :to="{ name: 'owner-dashboard' }"
        class="inline-flex min-h-11 items-center gap-2 rounded-xl px-3 font-bold text-walnut-soft hover:bg-limestone-deep"
        active-class="bg-erenik-light text-erenik!"
      >
        <Store class="size-4 shrink-0" aria-hidden="true" />
        {{ t('owner.dashboard') }}
      </RouterLink>
      <RouterLink
        :to="{ name: 'owner-profile' }"
        class="inline-flex min-h-11 items-center gap-2 rounded-xl px-3 font-bold text-walnut-soft hover:bg-limestone-deep"
        active-class="bg-erenik-light text-erenik!"
      >
        <UserRound class="size-4 shrink-0" aria-hidden="true" />
        {{ t('owner.profile') }}
      </RouterLink>
      <AppButton variant="quiet" class="ms-auto" :loading="signingOut" @click="logout">
        {{ t('owner.auth.signOut') }}
      </AppButton>
    </nav>
    <ErrorState v-if="error" class="mb-4" :error="error" />
    <RouterView :key="String(route.name) + String(route.params.id ?? '')" />
  </div>
</template>
