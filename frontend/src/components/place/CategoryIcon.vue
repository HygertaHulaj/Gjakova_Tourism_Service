<script setup lang="ts">
/** Icon for a category's `icon` name from the API. Unknown names fall back to a map pin. */
import { Church, Landmark, MapPin, ShoppingBag, Trees, Utensils } from 'lucide-vue-next'
import { computed, type Component } from 'vue'

const props = defineProps<{ name: string | null }>()

const ICONS: Record<string, Component> = {
  landmark: Landmark,
  church: Church,
  museum: Landmark,
  trees: Trees,
  utensils: Utensils,
  'shopping-bag': ShoppingBag,
}
const icon = computed(() => (props.name && ICONS[props.name]) || MapPin)
</script>

<template>
  <component :is="icon" aria-hidden="true" />
</template>
