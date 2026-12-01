<script setup lang="ts">
/** Labelled input with optional hint and error, wired for screen readers (aria-describedby / aria-invalid). */
import { useId } from 'vue'

const model = defineModel<string>({ required: true })
defineProps<{
  label: string
  type?: 'text' | 'email' | 'password'
  autocomplete?: string
  hint?: string
  error?: string | null
  required?: boolean
}>()
const id = useId()
</script>

<template>
  <div class="flex flex-col gap-1">
    <label :for="id" class="font-medium"
      >{{ label }}<span v-if="required" aria-hidden="true" class="ms-1 after:content-['*']"
    /></label>
    <input
      :id="id"
      v-model="model"
      :type="type ?? 'text'"
      :autocomplete="autocomplete"
      :required="required"
      :aria-invalid="error ? true : undefined"
      :aria-describedby="[hint ? `${id}-hint` : '', error ? `${id}-error` : ''].join(' ').trim() || undefined"
      class="interactive-field px-3.5 py-2 text-walnut"
    />
    <p v-if="hint" :id="`${id}-hint`" class="text-sm text-walnut-soft">{{ hint }}</p>
    <p v-if="error" :id="`${id}-error`" class="text-sm text-danger">{{ error }}</p>
  </div>
</template>
