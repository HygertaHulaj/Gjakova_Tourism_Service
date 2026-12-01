<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import AppButton from '@/components/ui/AppButton.vue'
import { useConfirmation } from '@/composables/useConfirmation'

const { t } = useI18n()
const { pending, settle } = useConfirmation()
const dialog = ref<HTMLDialogElement | null>(null)
let trigger: HTMLElement | null = null

watch(pending, async (details) => {
  const element = dialog.value
  if (!element) return
  if (details) {
    trigger = document.activeElement instanceof HTMLElement ? document.activeElement : null
    await nextTick()
    if (!pending.value) return
    if (typeof element.showModal === 'function') element.showModal()
    else element.setAttribute('open', '')
    element.querySelector<HTMLButtonElement>('button')?.focus()
  } else {
    if (typeof element.close === 'function') element.close()
    else element.removeAttribute('open')
    trigger?.focus()
    trigger = null
  }
})

onBeforeUnmount(() => {
  if (pending.value) settle(false)
})
</script>

<template>
  <dialog
    ref="dialog"
    aria-labelledby="confirm-heading"
    aria-describedby="confirm-description"
    class="m-auto w-[calc(100%-2rem)] max-w-md rounded-xl bg-limestone p-5 text-walnut shadow-xl backdrop:bg-walnut/45 sm:p-7"
    @cancel.prevent="settle(false)"
    @close="pending && settle(false)"
  >
    <template v-if="pending">
      <h2 id="confirm-heading" class="text-2xl">{{ pending.title }}</h2>
      <p id="confirm-description" class="mt-3">{{ pending.message }}</p>
      <div class="mt-6 flex flex-wrap justify-end gap-2">
        <AppButton variant="secondary" @click="settle(false)">{{ t('ux.goBack') }}</AppButton>
        <AppButton @click="settle(true)">{{ pending.confirmLabel }}</AppButton>
      </div>
    </template>
  </dialog>
</template>
