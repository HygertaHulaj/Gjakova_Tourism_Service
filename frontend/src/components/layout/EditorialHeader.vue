<script setup lang="ts">
import { useI18n } from 'vue-i18n'

defineProps<{ title: string; description: string; tall?: boolean }>()
const { t } = useI18n()
const base = import.meta.env.BASE_URL
const source =
  'https://commons.wikimedia.org/wiki/File:Gjakova_-_%C3%87arshia_e_Madhe_-_Big_Baazar_Panorama.JPG'
</script>

<template>
  <header
    class="inverse-surface editorial-header relative isolate flex overflow-hidden rounded-[var(--sn-radius-editorial)] bg-walnut text-white"
    :class="
      tall
        ? 'min-h-[21rem] items-end lg:min-h-[30rem]'
        : 'min-h-[14rem] items-end sm:min-h-[17rem] lg:min-h-[20rem]'
    "
  >
    <img
      :src="base + 'editorial/gjakova-bazaar-720.webp'"
      :srcset="`${base}editorial/gjakova-bazaar-720.webp 720w, ${base}editorial/gjakova-bazaar-1280.webp 1280w`"
      sizes="(max-width: 767px) 100vw, 1280px"
      alt=""
      width="1280"
      height="552"
      fetchpriority="high"
      class="absolute inset-0 -z-20 h-full w-full object-cover object-[46%_52%] sm:object-[center_53%]"
    />
    <div
      class="absolute inset-0 -z-10 bg-[linear-gradient(0deg,#2c1814ed_0%,#2c181488_57%,#52332122_100%)] sm:bg-[linear-gradient(90deg,#301b15f0_0%,#301b15c4_32%,#301b1540_68%,#301b1524_100%)]"
      aria-hidden="true"
    />
    <div class="w-full px-[clamp(1.25rem,5vw,4.5rem)] pt-10 pb-16">
      <h1 class="max-w-xl text-4xl leading-[0.99] tracking-[-0.025em]">{{ title }}</h1>
      <p class="mt-3 max-w-lg text-lg font-medium text-limestone">{{ description }}</p>
      <div v-if="$slots.default" class="mt-6"><slot /></div>
    </div>
    <div
      class="absolute inset-e-2.5 bottom-2.5 flex items-center gap-1.5 rounded-md bg-walnut/90 px-2 text-[0.7rem] font-medium"
    >
      <a
        :href="source"
        class="inline-flex min-h-11 items-center underline decoration-white/65 underline-offset-2"
      >
        {{ t('redesign.oldBazaarCredit') }}
      </a>
      <a
        href="https://creativecommons.org/licenses/by-sa/3.0/"
        class="inline-flex min-h-11 items-center underline decoration-white/65 underline-offset-2"
        >CC BY-SA 3.0</a
      >
    </div>
  </header>
</template>
