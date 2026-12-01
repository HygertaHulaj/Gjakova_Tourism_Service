<script setup lang="ts">
import { RouterView } from 'vue-router'
import ConfirmationHost from '@/components/ui/ConfirmationHost.vue'
import NotificationHost from '@/components/ui/NotificationHost.vue'
</script>

<template>
  <RouterView />
  <NotificationHost />
  <ConfirmationHost />
</template>
