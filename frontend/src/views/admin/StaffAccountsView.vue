<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import AppButton from '@/components/ui/AppButton.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import TextField from '@/components/ui/TextField.vue'
import { useAsync } from '@/composables/useAsync'
import { useConfirmation } from '@/composables/useConfirmation'
import { useNotifications } from '@/composables/useNotifications'
import { useUnsavedChanges } from '@/composables/useUnsavedChanges'
import { adminApi, staffRoles, type StaffAccount } from '@/services/adminApi'
import { toApiError, type ApiError } from '@/services/http'
import { useAuthStore } from '@/stores/auth'

const { t } = useI18n()
const auth = useAuthStore()
const { confirm } = useConfirmation()
const { notify } = useNotifications()
const list = useAsync(adminApi.users)
const selected = ref<StaffAccount | null>(null)
const editing = ref(false)
const resetting = ref(false)
const busy = ref(false)
const error = ref<ApiError | null>(null)
const roleError = ref(false)
const search = ref('')
const form = reactive({ name: '', email: '', password: '', roles: [] as StaffAccount['roles'], active: true })
const signature = () => JSON.stringify(form)
const saved = ref(signature())
const canDiscard = useUnsavedChanges(
  computed(() => editing.value && !busy.value && signature() !== saved.value),
)
const ownAccount = computed(() => selected.value?.id === auth.user?.id)
const items = computed(() =>
  (list.data.value ?? []).filter((account) =>
    (account.full_name + ' ' + account.email)
      .toLocaleLowerCase()
      .includes(search.value.trim().toLocaleLowerCase()),
  ),
)

async function open(account: StaffAccount | null, reset = false) {
  if (busy.value || !(await canDiscard())) return
  selected.value = account
  Object.assign(form, {
    name: account?.full_name ?? '',
    email: account?.email ?? '',
    password: '',
    roles: [...(account?.roles ?? [])],
    active: account?.is_active ?? true,
  })
  saved.value = signature()
  editing.value = true
  resetting.value = reset
  error.value = null
  roleError.value = false
}

async function close() {
  if (busy.value || !(await canDiscard())) return
  editing.value = false
  form.password = ''
}

async function save() {
  if (busy.value) return
  roleError.value = !resetting.value && !form.roles.length
  if (roleError.value) return
  const account = selected.value
  if (
    (resetting.value || (account?.is_active && !form.active)) &&
    !(await confirm({
      title: t(resetting.value ? 'staffUi.reset' : 'staffUi.deactivate'),
      message: t(resetting.value ? 'staffUi.resetBody' : 'staffUi.deactivateBody'),
      confirmLabel: t('ux.continue'),
    }))
  )
    return
  busy.value = true
  error.value = null
  try {
    const body = { full_name: form.name, roles: form.roles }
    if (resetting.value && account) await adminApi.resetUserPassword(account.id, form.password)
    else if (account) await adminApi.updateUser(account.id, { ...body, is_active: form.active })
    else await adminApi.createUser({ ...body, email: form.email, temporary_password: form.password })
    editing.value = false
    form.password = ''
    notify('success', t('staffUi.saved'))
    await list.run()
  } catch (cause) {
    error.value = toApiError(cause)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section class="mx-auto max-w-5xl">
    <header class="flex flex-wrap items-center justify-between gap-3">
      <h1 class="text-3xl">{{ t('staffUi.accounts') }}</h1>
      <AppButton :disabled="busy" @click="open(null)">{{ t('staffUi.add') }}</AppButton>
    </header>
    <form
      v-if="editing"
      class="mt-5 grid max-w-2xl gap-4 rounded-xl border border-stone bg-white p-5"
      @submit.prevent="save"
    >
      <h2 class="text-xl">
        {{ t(resetting ? 'staffUi.reset' : selected ? 'staffUi.edit' : 'staffUi.add') }}
      </h2>
      <p v-if="selected" class="break-all text-sm text-walnut-soft">{{ selected.email }}</p>
      <ErrorState v-if="error" :error="error" />
      <fieldset :disabled="busy" class="grid gap-4">
        <template v-if="!resetting">
          <TextField v-model="form.name" :label="t('owner.fields.fullName')" required />
          <TextField
            v-if="!selected"
            v-model="form.email"
            :label="t('owner.fields.email')"
            type="email"
            required
          />
          <fieldset class="grid gap-2" :aria-describedby="roleError ? 'staff-role-error' : undefined">
            <legend class="font-medium">{{ t('admin.dashboard.rolesTitle') }}</legend>
            <label v-for="role in staffRoles" :key="role" class="flex min-h-9 items-center gap-2">
              <input
                v-model="form.roles"
                type="checkbox"
                :value="role"
                :disabled="ownAccount && role === 'admin'"
              />
              {{ t('admin.roles.' + role) }}
            </label>
            <p v-if="roleError" id="staff-role-error" role="alert" class="text-sm text-danger">
              {{ t('staffUi.roleRequired') }}
            </p>
          </fieldset>
          <label v-if="selected" class="flex items-center gap-2">
            <input v-model="form.active" type="checkbox" :disabled="ownAccount" />{{ t('staffUi.active') }}
          </label>
        </template>
        <TextField
          v-if="!selected || resetting"
          v-model="form.password"
          :label="t('staffUi.temporaryPassword')"
          type="password"
          autocomplete="new-password"
          :hint="t('staffUi.passwordHint')"
          required
        />
        <div class="flex flex-wrap gap-3">
          <AppButton type="submit" :loading="busy">{{ t('owner.save') }}</AppButton>
          <AppButton variant="secondary" @click="close">{{ t('ux.goBack') }}</AppButton>
        </div>
      </fieldset>
    </form>
    <LoadingState v-if="list.loading.value" class="mt-5" />
    <ErrorState
      v-else-if="list.error.value"
      :error="list.error.value"
      retryable
      class="mt-5"
      @retry="list.run"
    />
    <template v-else>
      <label class="mt-5 grid max-w-sm gap-1"
        >{{ t('staffUi.search') }}
        <input
          v-model="search"
          type="search"
          class="min-h-11 rounded-md border border-stone-dark bg-white px-3"
        />
      </label>
      <p v-if="!items.length" class="mt-4" role="status">{{ t('staffUi.noAccounts') }}</p>
      <ul v-else class="mt-4 divide-y divide-stone rounded-xl border border-stone bg-white">
        <li
          v-for="account in items"
          :key="account.id"
          class="flex flex-wrap items-center justify-between gap-3 p-4"
        >
          <div class="min-w-0">
            <h2 class="font-semibold break-words">{{ account.full_name }}</h2>
            <p class="break-all text-sm">{{ account.email }}</p>
            <p class="mt-1 text-sm text-walnut-soft">
              {{ account.roles.map((role) => t('admin.roles.' + role)).join(', ') }} ·
              {{ t(account.is_active ? 'staffUi.active' : 'staffUi.inactive') }}
              <span v-if="account.must_change_password"> · {{ t('staffUi.mustChange') }}</span>
            </p>
          </div>
          <div class="flex flex-wrap gap-2">
            <AppButton variant="secondary" :disabled="busy" @click="open(account)">{{
              t('staffUi.edit')
            }}</AppButton>
            <AppButton
              v-if="account.id !== auth.user?.id"
              variant="quiet"
              :disabled="busy"
              @click="open(account, true)"
              >{{ t('staffUi.reset') }}</AppButton
            >
          </div>
        </li>
      </ul>
    </template>
  </section>
</template>
