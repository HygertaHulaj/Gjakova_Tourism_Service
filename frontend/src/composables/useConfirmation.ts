import { readonly, shallowRef } from 'vue'

interface Confirmation {
  title: string
  message: string
  confirmLabel: string
}

const pending = shallowRef<Confirmation | null>(null)
let resolvePending: ((result: boolean) => void) | undefined

function confirm(details: Confirmation): Promise<boolean> {
  if (pending.value) return Promise.resolve(false)
  return new Promise((resolve) => {
    resolvePending = resolve
    pending.value = details
  })
}

function settle(accepted: boolean) {
  const resolve = resolvePending
  resolvePending = undefined
  pending.value = null
  resolve?.(accepted)
}

export function useConfirmation() {
  return { pending: readonly(pending), confirm, settle }
}
