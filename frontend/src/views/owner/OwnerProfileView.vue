<script setup lang="ts">
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import AppButton from '@/components/ui/AppButton.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import TextField from '@/components/ui/TextField.vue'
import { useNotifications } from '@/composables/useNotifications'
import { useUnsavedChanges } from '@/composables/useUnsavedChanges'
import { toApiError, type ApiError } from '@/services/http'
import { useOwnerAuth } from '@/stores/ownerAuth'

const auth = useOwnerAuth()
const { notify } = useNotifications()
const { t } = useI18n()
const name = ref(auth.user?.full_name ?? '')
const phone = ref(auth.user?.phone ?? '')
const saving = ref(false)
const error = ref<ApiError | null>(null)
useUnsavedChanges(
  computed(
    () =>
      !saving.value &&
      (name.value !== (auth.user?.full_name ?? '') || phone.value !== (auth.user?.phone ?? '')),
  ),
)

async function save() {
  if (saving.value) return
  saving.value = true
  error.value = null
  try {
    await auth.updateProfile(name.value, phone.value)
    name.value = auth.user?.full_name ?? ''
    phone.value = auth.user?.phone ?? ''
    notify('success', t('owner.saved'))
  } catch (caught) {
    error.value = toApiError(caught)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <section class="max-w-2xl">
    <h1 class="text-3xl">{{ t('owner.profile') }}</h1>
    <p class="mt-2 text-walnut-soft">{{ t('owner.profileIntro') }}</p>
    <ErrorState v-if="error" :error="error" class="mt-5" />
    <form class="mt-6 grid gap-4 rounded-xl border border-stone bg-white p-5 sm:p-7" @submit.prevent="save">
      <div>
        <p class="font-medium">{{ t('owner.fields.email') }}</p>
        <p class="break-all">{{ auth.user?.email }}</p>
      </div>
      <TextField v-model="name" :label="t('owner.fields.fullName')" autocomplete="name" required />
      <TextField v-model="phone" :label="t('owner.fields.phone')" autocomplete="tel" />
      <div class="flex flex-wrap items-center gap-4">
        <AppButton type="submit" :loading="saving">{{ t('owner.save') }}</AppButton>
      </div>
    </form>
  </section>
</template>
