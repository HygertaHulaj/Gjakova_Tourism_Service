<script setup lang="ts">
/** Button or link styled as a button. 44px minimum height for touch targets. */
import { LoaderCircle } from 'lucide-vue-next'
import { computed } from 'vue'
import type { RouteLocationRaw } from 'vue-router'

const props = withDefaults(
  defineProps<{
    variant?: 'primary' | 'secondary' | 'quiet'
    to?: RouteLocationRaw
    type?: 'button' | 'submit'
    loading?: boolean
    disabled?: boolean
    block?: boolean
  }>(),
  { variant: 'primary', to: undefined, type: 'button', loading: false, disabled: false, block: false },
)

const classes = computed(() => [
  'inline-flex min-h-11 items-center justify-center gap-2 rounded-[var(--sn-radius-control)] px-4 text-center leading-tight font-bold transition-colors sm:px-5',
  'disabled:cursor-not-allowed disabled:opacity-60',
  props.block ? 'w-full' : '',
  {
    primary:
      'border border-transparent bg-erenik text-white shadow-xs hover:bg-erenik-dark active:bg-erenik-dark',
    secondary:
      'border border-stone-dark bg-white text-erenik-dark hover:border-erenik hover:bg-erenik-light active:bg-erenik-light',
    quiet: 'text-erenik underline-offset-4 hover:bg-erenik-light hover:underline active:bg-erenik-light',
  }[props.variant],
])
</script>

<template>
  <RouterLink v-if="to" :to="to" :class="classes"><slot /></RouterLink>
  <button
    v-else
    :type="type"
    :class="classes"
    :disabled="disabled || loading"
    :aria-busy="loading || undefined"
  >
    <LoaderCircle v-if="loading" class="size-4 animate-spin" aria-hidden="true" />
    <slot />
  </button>
</template>
