import { defineStore } from 'pinia'
import { ref } from 'vue'
import { toApiError } from '@/services/http'
import { configureOwnerSession, ownerApi } from '@/services/ownerApi'
import type { OwnerProfile, OwnerSession } from '@/types/owner'

export const useOwnerAuth = defineStore('owner-auth', () => {
  const user = ref<OwnerProfile | null>(null)
  const loaded = ref(false)
  let pending: Promise<void> | undefined

  function apply(session: OwnerSession | null) {
    user.value = session?.user ?? null
    loaded.value = true
    configureOwnerSession(session?.csrf_token ?? null, () => apply(null))
  }

  async function ensure(refresh = false) {
    if (loaded.value && !refresh) return
    pending ??= ownerApi
      .me()
      .then(apply)
      .catch((error: unknown) => {
        const status = toApiError(error).status
        if (status === 401 || status === 403) apply(null)
        else throw error
      })
      .finally(() => (pending = undefined))
    await pending
  }

  async function login(email: string, password: string) {
    apply(await ownerApi.login(email, password))
  }

  async function logout() {
    await ownerApi.logout()
    apply(null)
  }

  async function updateProfile(fullName: string, phone: string) {
    user.value = await ownerApi.profile(fullName, phone || null)
  }

  return { user, ensure, login, logout, updateProfile }
})
