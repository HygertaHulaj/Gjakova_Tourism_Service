<script setup lang="ts">
import { computed, ref, useId, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { localInstants, zoneOffsetMinutes } from '@/utils/plan'

const props = defineProps<{ label: string; timezone: string }>()
const model = defineModel<string>({ required: true })
const { t } = useI18n()
const input = ref<HTMLInputElement | null>(null)
const id = useId()
const wallTime = ref('')
const occurrence = ref('')
let emitted: string | undefined
const options = computed(() => {
  if (!wallTime.value) return []
  try {
    return localInstants(wallTime.value, props.timezone)
  } catch {
    return []
  }
})
const problem = computed(() =>
  wallTime.value && !options.value.length ? t('errors.code.invalid_local_start') : '',
)

watch(
  [model, () => props.timezone],
  ([value, zone], previous) => {
    if (value === emitted && previous?.[1] === zone) {
      emitted = undefined
      return
    }
    if (!value) return
    try {
      const instant = new Date(value)
      const shift = zoneOffsetMinutes(instant, zone)
      wallTime.value = new Date(instant.getTime() + shift * 60_000).toISOString().slice(0, 23)
      occurrence.value = instant.toISOString()
    } catch {
      // Keep the previous display while staff correct the time zone.
    }
  },
  { immediate: true },
)

watch([input, problem], () => input.value?.setCustomValidity(problem.value))

function update(value: string) {
  wallTime.value = value
  occurrence.value = options.value.length === 1 ? options.value[0]! : ''
  select(occurrence.value)
}

function select(value: string) {
  occurrence.value = value
  if (model.value === value) return
  emitted = value
  model.value = value
}
</script>

<template>
  <div class="grid min-w-0 gap-1">
    <label :for="id">{{ label }} <span aria-hidden="true">*</span></label>
    <input
      :id="id"
      ref="input"
      :value="wallTime"
      type="datetime-local"
      step="0.001"
      required
      :aria-invalid="!!problem"
      :aria-describedby="problem ? id + '-error' : undefined"
      @input="update(($event.target as HTMLInputElement).value)"
    />
    <p v-if="problem" :id="id + '-error'" class="text-sm text-danger">{{ problem }}</p>
    <label v-if="options.length === 2">
      {{ t('plan.repeatedStart') }}
      <select :value="occurrence" required @change="select(($event.target as HTMLSelectElement).value)">
        <option disabled value="">{{ t('plan.chooseOccurrence') }}</option>
        <option :value="options[0]">{{ t('plan.firstOccurrence') }}</option>
        <option :value="options[1]">{{ t('plan.secondOccurrence') }}</option>
      </select>
    </label>
  </div>
</template>
