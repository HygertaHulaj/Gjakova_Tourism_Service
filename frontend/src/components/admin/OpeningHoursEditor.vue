<script setup lang="ts">
/** Edits the opening-hours mode, weekly time slots and special dates; saves them together. */
import { Plus, Trash2 } from 'lucide-vue-next'
import { ref, useId, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import AppButton from '@/components/ui/AppButton.vue'
import type { OpeningHoursAdmin } from '@/types/api'
import { hoursBody } from '@/utils/placeForm'

const props = defineProps<{
  hours: OpeningHoursAdmin
  disabled?: boolean
  saving?: boolean
  embedded?: boolean
}>()
const emit = defineEmits<{ save: [hours: OpeningHoursAdmin] }>()
const { t } = useI18n()
const id = useId()

const clone = (h: OpeningHoursAdmin): OpeningHoursAdmin => JSON.parse(JSON.stringify(h)) as OpeningHoursAdmin
const draft = ref<OpeningHoursAdmin>(clone(props.hours))
watch(
  () => props.hours,
  (h) => (draft.value = clone(h)),
)

function addSlot() {
  const last = draft.value.weekly.at(-1)
  draft.value.weekly.push({
    weekday: last ? Math.min(last.weekday + 1, 6) : 0,
    opens_at: last?.opens_at ?? '09:00',
    closes_at: last?.closes_at ?? '17:00',
    valid_from: null,
    valid_to: null,
  })
}

function addException() {
  draft.value.exceptions.push({
    date: new Date().toISOString().slice(0, 10),
    is_closed: true,
    opens_at: null,
    closes_at: null,
    note: null,
  })
}

defineExpose({ value: () => hoursBody(draft.value) })

const input = 'min-h-11 rounded-md border border-stone-dark bg-white px-2 disabled:bg-limestone-deep'
</script>

<template>
  <component
    :is="embedded ? 'div' : 'form'"
    class="space-y-6"
    @submit.prevent="emit('save', hoursBody(draft))"
  >
    <fieldset :disabled="disabled" class="space-y-6">
      <div class="max-w-sm">
        <label :for="`${id}-mode`" class="mb-1 block font-medium">{{ t('admin.editor.hours.mode') }}</label>
        <select :id="`${id}-mode`" v-model="draft.mode" class="w-full" :class="input">
          <option
            v-for="m in ['regular', 'always_open', 'open_access', 'by_appointment', 'unknown']"
            :key="m"
            :value="m"
          >
            {{ t(`hoursMode.${m}`) }}
          </option>
        </select>
      </div>

      <div v-if="draft.mode === 'regular'">
        <ul class="space-y-2">
          <li v-for="(slot, i) in draft.weekly" :key="i" class="flex flex-wrap items-end gap-2">
            <label class="flex flex-col text-sm">
              {{ t('admin.editor.hours.weekday') }}
              <select v-model.number="slot.weekday" :class="input">
                <option v-for="d in 7" :key="d" :value="d - 1">{{ t(`weekdays.${d - 1}`) }}</option>
              </select>
            </label>
            <label class="flex flex-col text-sm">
              {{ t('admin.editor.hours.opens') }}
              <input v-model="slot.opens_at" type="time" required :class="input" />
            </label>
            <label class="flex flex-col text-sm">
              {{ t('admin.editor.hours.closes') }}
              <input v-model="slot.closes_at" type="time" required :class="input" />
            </label>
            <button
              type="button"
              class="flex size-11 items-center justify-center rounded-md text-danger hover:bg-danger-light"
              :aria-label="t('admin.editor.hours.remove')"
              @click="draft.weekly.splice(i, 1)"
            >
              <Trash2 class="size-5" aria-hidden="true" />
            </button>
          </li>
        </ul>
        <AppButton class="mt-3" variant="quiet" @click="addSlot">
          <Plus class="size-4" aria-hidden="true" />
          {{ t('admin.editor.hours.addSlot') }}
        </AppButton>
      </div>

      <div>
        <h3 class="font-sans text-base font-bold">{{ t('admin.editor.hours.exceptions') }}</h3>
        <ul class="mt-2 space-y-3">
          <li v-for="(e, i) in draft.exceptions" :key="i" class="flex flex-wrap items-end gap-2">
            <label class="flex flex-col text-sm">
              {{ t('admin.editor.hours.date') }}
              <input v-model="e.date" type="date" required :class="input" />
            </label>
            <label class="flex min-h-11 items-center gap-2 text-sm">
              <input v-model="e.is_closed" type="checkbox" class="size-5 accent-erenik" />
              {{ t('admin.editor.hours.closedAllDay') }}
            </label>
            <template v-if="!e.is_closed">
              <label class="flex flex-col text-sm">
                {{ t('admin.editor.hours.opens') }}
                <input v-model="e.opens_at" type="time" required :class="input" />
              </label>
              <label class="flex flex-col text-sm">
                {{ t('admin.editor.hours.closes') }}
                <input v-model="e.closes_at" type="time" required :class="input" />
              </label>
            </template>
            <label class="flex min-w-40 flex-1 flex-col text-sm">
              {{ t('admin.editor.hours.note') }}
              <input v-model="e.note" maxlength="300" :class="input" />
            </label>
            <button
              type="button"
              class="flex size-11 items-center justify-center rounded-md text-danger hover:bg-danger-light"
              :aria-label="t('admin.editor.hours.remove')"
              @click="draft.exceptions.splice(i, 1)"
            >
              <Trash2 class="size-5" aria-hidden="true" />
            </button>
          </li>
        </ul>
        <AppButton class="mt-3" variant="quiet" @click="addException">
          <Plus class="size-4" aria-hidden="true" />
          {{ t('admin.editor.hours.addException') }}
        </AppButton>
      </div>

      <AppButton v-if="!embedded" type="submit" :loading="saving">{{
        t('admin.editor.hours.save')
      }}</AppButton>
    </fieldset>
  </component>
</template>
