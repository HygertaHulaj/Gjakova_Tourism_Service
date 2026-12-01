<script setup lang="ts">
import { CircleAlert, CircleCheck, Info, TriangleAlert, X } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'
import { useNotifications } from '@/composables/useNotifications'

const { t } = useI18n()
const { notices, dismiss, pause, resume } = useNotifications()
const icons = { success: CircleCheck, error: CircleAlert, warning: TriangleAlert, info: Info }
const colors = {
  success: 'border-erenik text-erenik',
  error: 'border-danger text-danger',
  warning: 'border-ochre text-walnut',
  info: 'border-stone-dark text-walnut',
}
</script>

<template>
  <div
    class="pointer-events-none fixed inset-x-4 bottom-[calc(var(--sn-visitor-nav)+0.5rem)] z-40 grid gap-2 sm:start-auto sm:w-96 lg:bottom-6"
  >
    <div
      v-for="notice in notices"
      :key="notice.id"
      class="pointer-events-auto flex items-center gap-3 rounded-lg border-s-4 bg-white ps-3 shadow-lg ring-1 ring-stone"
      :class="colors[notice.tone]"
      @mouseenter="pause(notice.id)"
      @mouseleave="resume(notice.id)"
      @focusin="pause(notice.id)"
      @focusout="resume(notice.id)"
    >
      <component :is="icons[notice.tone]" class="size-5 shrink-0" aria-hidden="true" />
      <p
        :role="notice.tone === 'error' || notice.tone === 'warning' ? 'alert' : 'status'"
        class="min-w-0 flex-1 py-2 text-sm font-medium break-words text-walnut"
      >
        {{ notice.message }}
      </p>
      <button
        type="button"
        :aria-label="t('ux.dismiss')"
        class="grid size-11 shrink-0 place-items-center rounded text-walnut-soft hover:bg-limestone"
        @click="dismiss(notice.id)"
      >
        <X class="size-4" aria-hidden="true" />
      </button>
    </div>
  </div>
</template>
