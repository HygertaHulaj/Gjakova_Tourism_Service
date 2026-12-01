<script setup lang="ts">
/**
 * "Ask about Gjakova": answers come only from verified, published content (ADR-41). With AI on, a short answer is
 * written from the sources and checked by the server; otherwise the matching verified pages are shown. Every result
 * lists its sources. The question is kept in the page only (not in the URL, not stored by the server).
 */
import { BookOpenText, ExternalLink, MapPin, SearchX, Sparkles } from 'lucide-vue-next'
import { computed, ref, shallowRef } from 'vue'
import { useI18n } from 'vue-i18n'
import AppButton from '@/components/ui/AppButton.vue'
import DemoBadge from '@/components/ui/DemoBadge.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import { useLocaleRoute } from '@/composables/useLocaleRoute'
import { toApiError, type ApiError } from '@/services/http'
import { publicApi } from '@/services/publicApi'
import type { AssistantOut } from '@/types/api'

const MAX = 500
const { t, tm, rt } = useI18n()
const { locale: lang, to } = useLocaleRoute()

const question = ref('')
const asked = ref('')
const result = shallowRef<AssistantOut | null>(null)
const loading = ref(false)
const error = ref<ApiError | null>(null)

const examples = computed(() => (tm('ask.examples') as unknown[]).map((e) => rt(e as never)))
const canAsk = computed(() => question.value.trim().length >= 3 && !loading.value)

async function submit() {
  if (!canAsk.value) return
  loading.value = true
  error.value = null
  asked.value = question.value.trim()
  try {
    result.value = await publicApi.ask(lang.value, asked.value)
  } catch (caught) {
    error.value = toApiError(caught)
    result.value = null
  } finally {
    loading.value = false
  }
}

function useExample(text: string) {
  question.value = text
  void submit()
}

const heading = computed(() => {
  const r = result.value
  if (!r) return ''
  if (r.mode === 'ai') return t('ask.answerTitle')
  if (r.mode === 'none') return t('ask.noneTitle')
  return r.notice === 'not_in_sources' || r.notice === 'unverified_answer'
    ? t('ask.relatedTitle')
    : t('ask.foundTitle')
})
</script>

<template>
  <div class="mx-auto max-w-3xl px-4 py-8 sm:px-6 sm:py-12">
    <h1 class="text-3xl sm:text-4xl">{{ t('ask.title') }}</h1>
    <p class="mt-2 text-lg text-walnut-soft">{{ t('ask.lead') }}</p>

    <form class="mt-6 space-y-3" @submit.prevent="submit">
      <label for="question" class="font-medium">{{ t('ask.label') }}</label>
      <textarea
        id="question"
        v-model="question"
        rows="3"
        :maxlength="MAX"
        aria-describedby="question-hint"
        class="block w-full rounded-md border border-stone-dark bg-white p-3 text-walnut"
        @keydown.enter.exact.prevent="submit"
      />
      <div class="flex flex-wrap items-center justify-between gap-3">
        <p id="question-hint" class="text-sm text-walnut-soft">
          {{ t('ask.hint') }} <span class="tabular-nums">({{ question.length }}/{{ MAX }})</span>
        </p>
        <AppButton type="submit" :loading="loading" :disabled="!canAsk">{{ t('ask.submit') }}</AppButton>
      </div>
    </form>

    <div v-if="!result && !error && !loading" class="mt-6">
      <p class="text-sm font-medium">{{ t('ask.tryLabel') }}</p>
      <ul class="mt-2 flex flex-wrap gap-2">
        <li v-for="example in examples" :key="example">
          <button
            type="button"
            class="min-h-11 rounded-full border border-stone-dark bg-white px-4 text-left hover:border-erenik"
            @click="useExample(example)"
          >
            {{ example }}
          </button>
        </li>
      </ul>
    </div>

    <section aria-live="polite" :aria-busy="loading" class="mt-8">
      <ErrorState v-if="error" :error="error" />
      <template v-else-if="result">
        <p class="text-sm text-walnut-soft">
          <span class="sr-only">{{ t('ask.youAsked') }}</span>“{{ asked }}”
        </p>
        <h2 class="mt-1 flex items-center gap-2 text-2xl">
          <Sparkles v-if="result.mode === 'ai'" class="size-5 text-erenik" aria-hidden="true" />
          <SearchX v-else-if="result.mode === 'none'" class="size-5 text-walnut-soft" aria-hidden="true" />
          <BookOpenText v-else class="size-5 text-erenik" aria-hidden="true" />
          {{ heading }}
        </h2>

        <div v-if="result.mode === 'ai'" class="mt-3 rounded-lg bg-white p-4 ring-1 ring-stone">
          <p class="text-lg leading-relaxed">{{ result.answer }}</p>
          <p class="mt-3 text-sm text-walnut-soft">{{ t('ask.aiNote') }}</p>
        </div>
        <p v-else-if="result.mode === 'none'" class="mt-2 text-walnut-soft">
          {{ t('ask.noneText') }}
          <RouterLink :to="to('explore')" class="text-erenik underline">{{ t('nav.explore') }}</RouterLink>
          ·
          <RouterLink :to="to('map')" class="text-erenik underline">{{ t('nav.map') }}</RouterLink>
        </p>
        <p v-else class="mt-2 text-walnut-soft">{{ t(`ask.notice.${result.notice ?? 'ai_off'}`) }}</p>

        <template v-if="result.sources.length">
          <h3 class="mt-8 text-lg font-medium">{{ t('ask.sources') }}</h3>
          <ol class="mt-3 space-y-3">
            <li
              v-for="source in result.sources"
              :key="source.id"
              class="rounded-lg bg-white p-4 ring-1 ring-stone"
            >
              <p class="flex flex-wrap items-center gap-x-2 gap-y-1">
                <RouterLink
                  v-if="source.place_slug"
                  :to="to('place', { slug: source.place_slug })"
                  class="font-medium text-erenik hover:underline"
                >
                  {{ source.type === 'place' ? source.title : source.place_name }}
                </RouterLink>
                <span v-if="source.type === 'document'" class="font-medium">{{ source.title }}</span>
                <DemoBadge v-if="source.is_demo" />
                <span v-if="source.locale !== lang" class="text-sm text-walnut-soft">
                  {{ t(`ask.sourceIn.${source.locale}`) }}
                </span>
              </p>
              <p class="mt-1 text-walnut-soft">{{ source.snippet }}</p>
              <p
                v-if="source.source_label"
                class="mt-2 flex flex-wrap items-center gap-1 text-sm text-walnut-soft"
              >
                {{ t('ask.sourceLabel', { source: source.source_label }) }}
                <a
                  v-if="source.source_url"
                  :href="source.source_url"
                  target="_blank"
                  rel="noopener noreferrer"
                  class="inline-flex items-center gap-1 text-erenik underline"
                >
                  {{ t('ask.openSource') }}<ExternalLink class="size-3.5" aria-hidden="true" />
                </a>
              </p>
              <RouterLink
                v-if="source.place_slug"
                :to="{ ...to('map'), query: { place: source.place_slug } }"
                class="mt-1 inline-flex min-h-11 items-center gap-1 text-sm text-erenik underline"
              >
                <MapPin class="size-4" aria-hidden="true" />{{ t('place.showOnMap') }}
              </RouterLink>
            </li>
          </ol>
        </template>
      </template>
    </section>

    <p class="mt-10 border-t border-stone pt-4 text-sm text-walnut-soft">{{ t('ask.privacy') }}</p>
  </div>
</template>
