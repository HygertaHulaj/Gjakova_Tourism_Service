<script setup lang="ts">
/**
 * Verified documents for the visitor assistant (ADR-41): editors write or import text, a second person approves it,
 * and only approved documents are searchable. The test box shows what the assistant would find, without AI.
 */
import { Eye, FileUp, Landmark, Plus, Search } from 'lucide-vue-next'
import { computed, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import AppButton from '@/components/ui/AppButton.vue'
import DemoBadge from '@/components/ui/DemoBadge.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { useAsync } from '@/composables/useAsync'
import { useConfirmation } from '@/composables/useConfirmation'
import { useNotifications } from '@/composables/useNotifications'
import { useUnsavedChanges } from '@/composables/useUnsavedChanges'
import { toApiError, type ApiError } from '@/services/http'
import { knowledgeApi } from '@/services/knowledgeApi'
import { adminPlacesApi } from '@/services/adminPlacesApi'
import { adminApi } from '@/services/adminApi'
import { useAuthStore } from '@/stores/auth'
import { useRevealOnNarrow } from '@/composables/useRevealOnNarrow'
import type {
  DocumentAction,
  DocumentSection,
  KnowledgeDocument,
  KnowledgeDocumentIn,
  KnowledgeHit,
} from '@/types/api'
import ExpandableStory from '@/components/heritage/ExpandableStory.vue'
import { heritageApi, type HeritageImportReport, type StorySection } from '@/services/heritageApi'

const { t } = useI18n()
const { notify } = useNotifications()
const { confirm } = useConfirmation()
const auth = useAuthStore()
const assistant = useAsync(() => adminApi.assistantStatus(), { immediate: auth.can('ai.manage') })
const checkingAssistant = ref(false)
const assistantError = ref<ApiError | null>(null)
async function checkAssistant() {
  if (checkingAssistant.value) return
  checkingAssistant.value = true
  assistantError.value = null
  try {
    const ok = await adminApi.checkAssistant()
    notify(ok ? 'success' : 'error', t(ok ? 'staffUi.assistantReady' : 'staffUi.assistantUnavailable'))
    await assistant.run()
  } catch (cause) {
    assistantError.value = toApiError(cause)
  } finally {
    checkingAssistant.value = false
  }
}
const documents = useAsync(() => knowledgeApi.list())
const canEdit = computed(() => auth.can('places.edit'))
// Place IDs come from the admin list (editors only); others just see the linked place's address.
const places = useAsync(async () => (canEdit.value ? (await adminPlacesApi.list({ size: 100 })).items : []))

const selectedId = ref<string | null>(null)
const editor = useRevealOnNarrow('editorEl')
const editing = ref(false)
const form = reactive<KnowledgeDocumentIn>(emptyForm())
const error = ref<ApiError | null>(null)
const savedForm = ref(JSON.stringify(form))
const canDiscard = useUnsavedChanges(
  computed(() => editing.value && canEdit.value && JSON.stringify(form) !== savedForm.value),
)
const busy = ref<string | null>(null)
const extractWarning = ref('')

const selected = computed(() => documents.data.value?.find((d) => d.id === selectedId.value) ?? null)

function emptyForm(): KnowledgeDocumentIn {
  return {
    title: '',
    locale: 'sq',
    body: '',
    source_label: '',
    source_url: null,
    place_id: null,
    section: null,
    series_slug: null,
    source_pages: null,
    rights_note: null,
    highlights: [],
    sort_order: 0,
  }
}

const SECTIONS: DocumentSection[] = [
  'history',
  'architecture',
  'exhibitions',
  'crafts',
  'artifacts',
  'textiles',
  'household',
  'festival',
]
// Highlights are edited as plain lines: "Title | detail | pages" (detail and pages optional).
const highlightText = ref('')
function highlightsToText(items: KnowledgeDocumentIn['highlights'] = []): string {
  return items
    .map((h) => [h.title, h.detail ?? '', h.pages ?? ''].join(' | ').replace(/( \| )+$/, ''))
    .join('\n')
}
function textToHighlights(text: string): NonNullable<KnowledgeDocumentIn['highlights']> {
  return text
    .split('\n')
    .map((line) => line.split('|').map((part) => part.trim()))
    .filter(([title]) => !!title)
    .map(([title, detail, pages]) => ({ title: title!, detail: detail || null, pages: pages || null }))
}
watch(highlightText, (text) => (form.highlights = textToHighlights(text)))
const preview = ref(false)
const previewSection = computed<StorySection>(() => ({
  section: (form.section && form.section !== 'festival'
    ? form.section
    : 'history') as StorySection['section'],
  locale: form.locale,
  title: form.title,
  body: form.body,
  highlights: form.highlights ?? [],
  source_label: form.source_label,
  source_url: form.source_url,
  source_pages: form.source_pages ?? null,
  approved_at: null,
}))
const filter = ref<'all' | 'heritage' | 'drafts'>('all')
const visibleDocuments = computed(() =>
  (documents.data.value ?? []).filter(
    (d) =>
      filter.value === 'all' ||
      (filter.value === 'heritage' && !!d.section) ||
      (filter.value === 'drafts' && d.status === 'draft'),
  ),
)

// --- heritage draft import (idempotent; never publishes) ---
const importForm = reactive({ places: true, museum: true, festival: true, placeSlug: '' })
const importReport = ref<HeritageImportReport | null>(null)
async function runImport(dryRun: boolean) {
  if (busy.value) return
  const scopes = (['places', 'museum', 'festival'] as const).filter((s) => importForm[s])
  if (!scopes.length) return
  busy.value = dryRun ? 'import-check' : 'import'
  error.value = null
  try {
    importReport.value = await heritageApi.importDrafts({
      scopes: [...scopes],
      place_slug: importForm.placeSlug.trim() || null,
      dry_run: dryRun,
    })
    if (!dryRun) {
      await documents.run()
      notify('success', t('heritageAdmin.imported', { n: importReport.value.created.length }))
    }
  } catch (caught) {
    error.value = toApiError(caught)
  } finally {
    busy.value = null
  }
}

async function startNew() {
  if (busy.value || !(await canDiscard())) return
  Object.assign(form, emptyForm())
  highlightText.value = ''
  selectedId.value = null
  editing.value = true
  savedForm.value = JSON.stringify(form)
  error.value = null
  void editor.reveal()
}

async function open(document: KnowledgeDocument) {
  if (busy.value || !(await canDiscard())) return
  showDocument(document)
  void editor.reveal()
}

function showDocument(document: KnowledgeDocument) {
  selectedId.value = document.id
  Object.assign(form, {
    title: document.title,
    locale: document.locale,
    body: document.body,
    source_label: document.source_label,
    source_url: document.source_url,
    place_id: document.place_id,
    section: document.section ?? null,
    series_slug: document.series_slug ?? null,
    source_pages: document.source_pages ?? null,
    rights_note: document.rights_note ?? null,
    highlights: document.highlights ?? [],
    sort_order: document.sort_order ?? 0,
  })
  highlightText.value = highlightsToText(document.highlights)
  preview.value = false
  editing.value = true
  savedForm.value = JSON.stringify(form)
  error.value = null
}

function store(updated: KnowledgeDocument) {
  const list = documents.data.value ?? []
  const index = list.findIndex((d) => d.id === updated.id)
  documents.data.value =
    index >= 0 ? list.map((d) => (d.id === updated.id ? updated : d)) : [updated, ...list]
  selectedId.value = updated.id
}

async function run(key: string, work: () => Promise<KnowledgeDocument>, done: string) {
  if (busy.value) return
  busy.value = key
  error.value = null
  try {
    const updated = await work()
    store(updated)
    showDocument(updated)
    notify('success', done)
  } catch (caught) {
    error.value = toApiError(caught)
  } finally {
    busy.value = null
  }
}

function save() {
  const body = {
    ...form,
    source_url: form.source_url?.trim() || null,
    place_id: form.place_id || null,
    section: form.section || null,
    series_slug: form.series_slug?.trim() || null,
    source_pages: form.source_pages?.trim() || null,
    rights_note: form.rights_note?.trim() || null,
  }
  const id = selectedId.value
  void run(
    'save',
    () => (id ? knowledgeApi.update(id, body) : knowledgeApi.create(body)),
    t('knowledge.saved'),
  )
}

async function act(action: DocumentAction) {
  const id = selectedId.value
  if (!id || busy.value || !(await canDiscard())) return
  if (
    action === 'archive' &&
    !(await confirm({
      title: t('ux.confirmPublicationTitle'),
      message: t('ux.knowledgeArchiveBody'),
      confirmLabel: t('knowledge.actions.archive'),
    }))
  )
    return
  await run(action, () => knowledgeApi.act(id, action), t(`knowledge.done.${action}`))
}

async function importFile(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file || busy.value) return
  busy.value = 'extract'
  error.value = null
  extractWarning.value = ''
  try {
    const extracted = await knowledgeApi.extract(file)
    form.body = extracted.text
    if (!form.title) form.title = file.name.replace(/\.[^.]+$/, '')
    extractWarning.value = extracted.warnings.includes('no_text_found')
      ? t('knowledge.noTextFound')
      : t('knowledge.checkExtracted')
  } catch (caught) {
    error.value = toApiError(caught)
  } finally {
    busy.value = null
  }
}

// --- search test ---
const query = reactive({ q: '', lang: 'sq' as 'sq' | 'en' })
const hits = ref<KnowledgeHit[] | null>(null)
async function testSearch() {
  if (query.q.trim().length < 2) return
  busy.value = 'search'
  try {
    hits.value = await knowledgeApi.search(query.q.trim(), query.lang)
  } catch (caught) {
    error.value = toApiError(caught)
  } finally {
    busy.value = null
  }
}

const STATUS_STYLES: Record<string, string> = {
  draft: 'bg-ochre-light ring-ochre',
  approved: 'bg-green-50 text-green-900 ring-green-700',
  archived: 'bg-stone text-walnut-soft ring-stone-dark',
}
const input = 'min-h-11 w-full rounded-md border border-stone-dark bg-white px-3'
</script>

<template>
  <div class="space-y-8">
    <header class="flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 class="text-3xl">{{ t('knowledge.title') }}</h1>
        <p class="mt-1 max-w-2xl text-walnut-soft">{{ t('knowledge.lead') }}</p>
      </div>
      <AppButton v-if="canEdit" @click="startNew"
        ><Plus class="size-4" aria-hidden="true" />{{ t('knowledge.new') }}</AppButton
      >
    </header>
    <section v-if="auth.can('ai.manage')" class="rounded-xl border border-stone bg-white p-4">
      <h2 class="text-xl">{{ t('staffUi.assistant') }}</h2>
      <LoadingState v-if="assistant.loading.value" class="mt-2" />
      <ErrorState
        v-else-if="assistant.error.value"
        :error="assistant.error.value"
        retryable
        @retry="assistant.run"
      />
      <div v-else-if="assistant.data.value" class="mt-2 flex flex-wrap items-center gap-x-4 gap-y-2">
        <p>{{ t(assistant.data.value.enabled ? 'staffUi.assistantOn' : 'staffUi.assistantOff') }}</p>
        <p v-if="assistant.data.value.enabled" class="text-sm text-walnut-soft">
          {{ t('staffUi.assistantRequests', { count: assistant.data.value.usage_today.requests }) }}
        </p>
        <AppButton
          v-if="assistant.data.value.enabled"
          variant="secondary"
          :loading="checkingAssistant"
          @click="checkAssistant"
          >{{ t('staffUi.checkAssistant') }}</AppButton
        >
      </div>
      <ErrorState v-if="assistantError" class="mt-2" :error="assistantError" />
    </section>

    <section
      v-if="canEdit"
      class="rounded-xl border border-ochre/40 bg-ochre-light p-4 sm:p-5"
      aria-labelledby="heritage-import-title"
    >
      <h2 id="heritage-import-title" class="flex items-center gap-2 text-xl">
        <Landmark class="size-5" aria-hidden="true" />{{ t('heritageAdmin.importTitle') }}
      </h2>
      <p class="mt-1 max-w-3xl text-sm">{{ t('heritageAdmin.importLead') }}</p>
      <div class="mt-3 flex flex-wrap items-end gap-4">
        <label class="flex min-h-11 items-center gap-2">
          <input v-model="importForm.places" type="checkbox" class="size-5 accent-erenik" />
          {{ t('heritageAdmin.places') }}
        </label>
        <label class="flex min-h-11 items-center gap-2">
          <input v-model="importForm.museum" type="checkbox" class="size-5 accent-erenik" />
          {{ t('heritageAdmin.museum') }}
        </label>
        <label class="flex min-h-11 items-center gap-2">
          <input v-model="importForm.festival" type="checkbox" class="size-5 accent-erenik" />
          {{ t('heritageAdmin.festival') }}
        </label>
        <label class="flex flex-col gap-1">
          <span class="text-sm font-medium">{{ t('heritageAdmin.placeSlug') }}</span>
          <input
            v-model="importForm.placeSlug"
            :class="input"
            class="sm:w-72"
            pattern="[a-z0-9]+(-[a-z0-9]+)*"
            :placeholder="t('heritageAdmin.placeSlugHint')"
          />
        </label>
        <AppButton variant="secondary" :loading="busy === 'import-check'" @click="runImport(true)">{{
          t('heritageAdmin.check')
        }}</AppButton>
        <AppButton :loading="busy === 'import'" @click="runImport(false)">{{
          t('heritageAdmin.import')
        }}</AppButton>
      </div>
      <div v-if="importReport" class="mt-3 rounded-md bg-white p-3 text-sm" role="status">
        <p class="font-semibold">
          {{ importReport.dry_run ? t('heritageAdmin.checkResult') : t('heritageAdmin.importResult') }}
        </p>
        <p v-if="importForm.museum">
          {{
            importReport.place_slug
              ? t('heritageAdmin.placeFound', { slug: importReport.place_slug })
              : importReport.place_ambiguous
                ? t('heritageAdmin.placeAmbiguous')
                : t('heritageAdmin.placeMissing')
          }}
        </p>
        <ul class="mt-1 list-inside list-disc">
          <li v-if="importForm.places">
            {{ t('heritageAdmin.placesCreated', { n: importReport.places_created.length }) }}
            <template v-if="importReport.places_existing.length"
              >· {{ t('heritageAdmin.placesExisting', { n: importReport.places_existing.length }) }}</template
            >
          </li>
          <li>{{ t('heritageAdmin.created', { n: importReport.created.length }) }}</li>
          <li>{{ t('heritageAdmin.linked', { n: importReport.linked.length }) }}</li>
          <li>{{ t('heritageAdmin.unchanged', { n: importReport.unchanged.length }) }}</li>
          <li>{{ t('heritageAdmin.kept', { n: importReport.kept_changed.length }) }}</li>
        </ul>
        <p class="mt-1 text-walnut-soft">{{ t('heritageAdmin.reviewNext') }}</p>
      </div>
    </section>

    <ErrorState
      v-if="documents.error.value"
      :error="documents.error.value"
      retryable
      @retry="documents.run()"
    />
    <LoadingState v-else-if="documents.loading.value && !documents.data.value" />

    <div v-else class="grid gap-8 lg:grid-cols-[20rem_minmax(0,1fr)]">
      <section :aria-label="t('knowledge.listLabel')">
        <div class="mb-2 flex flex-wrap gap-1" role="group" :aria-label="t('heritageAdmin.filter')">
          <button
            v-for="key in ['all', 'heritage', 'drafts'] as const"
            :key="key"
            type="button"
            class="min-h-11 rounded-full border px-3 text-sm"
            :class="filter === key ? 'border-erenik bg-erenik text-white' : 'border-stone-dark bg-white'"
            :aria-pressed="filter === key"
            @click="filter = key"
          >
            {{ t('heritageAdmin.filters.' + key) }}
          </button>
        </div>
        <p v-if="!documents.data.value?.length" class="text-walnut-soft">{{ t('knowledge.empty') }}</p>
        <ul class="divide-y divide-stone rounded-lg bg-white ring-1 ring-stone">
          <li v-for="doc in visibleDocuments" :key="doc.id">
            <button
              type="button"
              class="block w-full p-3 text-left hover:bg-limestone"
              :aria-current="doc.id === selectedId ? 'true' : undefined"
              :class="doc.id === selectedId ? 'bg-limestone' : ''"
              @click="open(doc)"
            >
              <span class="block font-medium">{{ doc.title }}</span>
              <span class="mt-1 flex flex-wrap items-center gap-2 text-sm text-walnut-soft">
                <span class="rounded-md px-2 py-0.5 ring-1" :class="STATUS_STYLES[doc.status]">
                  {{ t(`knowledge.status.${doc.status}`) }}
                </span>
                {{ t(`language.${doc.locale}`) }}
                <span v-if="doc.section" class="rounded bg-limestone-deep px-1.5">{{
                  t('heritageAdmin.sections.' + doc.section)
                }}</span>
                <DemoBadge v-if="doc.is_demo" />
              </span>
            </button>
          </li>
        </ul>
      </section>

      <section
        v-if="editing"
        ref="editorEl"
        :aria-label="t('knowledge.editorLabel')"
        class="scroll-mt-20 space-y-4 rounded-lg bg-white p-4 ring-1 ring-stone sm:p-6"
      >
        <div v-if="selected" class="flex flex-wrap items-center gap-2 text-sm">
          <span class="rounded-md px-2 py-0.5 ring-1" :class="STATUS_STYLES[selected.status]">
            {{ t(`knowledge.status.${selected.status}`) }}
          </span>
          <span class="text-walnut-soft">{{
            t('knowledge.chunks', { n: selected.indexed_chunks }, selected.indexed_chunks)
          }}</span>
          <span v-if="selected.own && selected.status === 'draft'" class="text-walnut-soft">{{
            t('knowledge.ownNote')
          }}</span>
        </div>
        <p v-if="selected?.status === 'approved'" class="rounded-md bg-ochre-light px-3 py-2 text-sm">
          {{ t('knowledge.editApprovedNote') }}
        </p>

        <form class="space-y-4" @submit.prevent="save">
          <fieldset :disabled="!canEdit || selected?.status === 'archived'" class="space-y-4">
            <div class="grid gap-4 sm:grid-cols-[minmax(0,1fr)_10rem]">
              <label class="flex flex-col gap-1">
                <span class="font-medium">{{ t('knowledge.fields.title') }}</span>
                <input v-model="form.title" required minlength="3" maxlength="200" :class="input" />
              </label>
              <label class="flex flex-col gap-1">
                <span class="font-medium">{{ t('knowledge.fields.locale') }}</span>
                <select v-model="form.locale" :class="input">
                  <option value="sq">{{ t('language.sq') }}</option>
                  <option value="en">{{ t('language.en') }}</option>
                </select>
              </label>
            </div>
            <label class="flex flex-col gap-1">
              <span class="font-medium">{{ t('knowledge.fields.source') }}</span>
              <input
                v-model="form.source_label"
                required
                minlength="3"
                maxlength="300"
                :class="input"
                aria-describedby="source-hint"
              />
              <span id="source-hint" class="text-sm text-walnut-soft">{{
                t('knowledge.fields.sourceHint')
              }}</span>
            </label>
            <div class="grid gap-4 sm:grid-cols-2">
              <label class="flex flex-col gap-1">
                <span class="font-medium">{{ t('knowledge.fields.sourceUrl') }}</span>
                <input
                  v-model="form.source_url"
                  type="url"
                  maxlength="500"
                  placeholder="https://"
                  :class="input"
                />
              </label>
              <label class="flex flex-col gap-1">
                <span class="font-medium">{{ t('knowledge.fields.place') }}</span>
                <select v-model="form.place_id" :class="input">
                  <option :value="null">{{ t('knowledge.fields.noPlace') }}</option>
                  <option v-for="p in places.data.value ?? []" :key="p.id" :value="p.id">{{ p.name }}</option>
                </select>
              </label>
            </div>
            <fieldset class="space-y-3 rounded-md border border-stone p-3">
              <legend class="px-1 font-medium">{{ t('heritageAdmin.metadata') }}</legend>
              <p class="text-sm text-walnut-soft">{{ t('heritageAdmin.metadataHint') }}</p>
              <div class="grid gap-3 sm:grid-cols-3">
                <label class="flex flex-col gap-1">
                  <span class="text-sm font-medium">{{ t('heritageAdmin.section') }}</span>
                  <select v-model="form.section" :class="input">
                    <option :value="null">{{ t('heritageAdmin.noSection') }}</option>
                    <option v-for="key in SECTIONS" :key="key" :value="key">
                      {{ t('heritageAdmin.sections.' + key) }}
                    </option>
                  </select>
                </label>
                <label class="flex flex-col gap-1">
                  <span class="text-sm font-medium">{{ t('heritageAdmin.pages') }}</span>
                  <input v-model="form.source_pages" maxlength="100" :class="input" placeholder="pp. 16–17" />
                </label>
                <label class="flex flex-col gap-1">
                  <span class="text-sm font-medium">{{ t('heritageAdmin.order') }}</span>
                  <input v-model.number="form.sort_order" type="number" min="0" max="100" :class="input" />
                </label>
              </div>
              <label v-if="form.section === 'festival'" class="flex flex-col gap-1">
                <span class="text-sm font-medium">{{ t('heritageAdmin.series') }}</span>
                <input
                  v-model="form.series_slug"
                  required
                  pattern="[a-z0-9]+(-[a-z0-9]+)*"
                  maxlength="120"
                  :class="input"
                  placeholder="ditet-e-nentorit"
                />
              </label>
              <label class="flex flex-col gap-1">
                <span class="text-sm font-medium">{{ t('heritageAdmin.rights') }}</span>
                <textarea
                  v-model="form.rights_note"
                  maxlength="500"
                  rows="2"
                  class="w-full rounded-md border border-stone-dark bg-white p-2 text-sm"
                />
              </label>
              <label class="flex flex-col gap-1">
                <span class="text-sm font-medium">{{ t('heritageAdmin.highlights') }}</span>
                <textarea
                  v-model="highlightText"
                  rows="4"
                  class="w-full rounded-md border border-stone-dark bg-white p-2 font-mono text-sm"
                  aria-describedby="highlights-hint"
                />
                <span id="highlights-hint" class="text-sm text-walnut-soft">{{
                  t('heritageAdmin.highlightsHint')
                }}</span>
              </label>
            </fieldset>
            <div class="flex flex-col gap-1">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <label for="doc-body" class="font-medium">{{ t('knowledge.fields.body') }}</label>
                <label
                  class="inline-flex min-h-11 cursor-pointer items-center gap-2 text-sm text-erenik underline"
                >
                  <FileUp class="size-4" aria-hidden="true" />{{ t('knowledge.import') }}
                  <input type="file" accept=".txt,.md,.pdf" class="sr-only" @change="importFile" />
                </label>
              </div>
              <textarea
                id="doc-body"
                v-model="form.body"
                required
                minlength="20"
                maxlength="50000"
                rows="14"
                aria-describedby="body-hint"
                class="w-full rounded-md border border-stone-dark bg-white p-3 font-mono text-sm"
              />
              <span id="body-hint" class="text-sm text-walnut-soft">{{
                t('knowledge.fields.bodyHint')
              }}</span>
              <p v-if="extractWarning" role="status" class="text-sm">{{ extractWarning }}</p>
            </div>
          </fieldset>

          <ErrorState v-if="error" :error="error" />

          <div v-if="form.section && preview" class="rounded-md bg-limestone p-3">
            <p class="mb-2 text-sm font-semibold">{{ t('heritageAdmin.previewTitle') }}</p>
            <ExpandableStory :section="previewSection" open :items-label="t('heritageAdmin.highlights')" />
          </div>

          <div class="flex flex-wrap gap-2">
            <AppButton
              v-if="form.section"
              variant="quiet"
              :aria-pressed="preview"
              @click="preview = !preview"
            >
              <Eye class="size-4" aria-hidden="true" />{{ t('heritageAdmin.preview') }}
            </AppButton>
            <AppButton
              v-if="canEdit && selected?.status !== 'archived'"
              type="submit"
              :loading="busy === 'save'"
            >
              {{ t('knowledge.save') }}
            </AppButton>
            <AppButton
              v-for="action in (['approve', 'archive', 'restore'] as const).filter((a) =>
                selected?.allowed_actions.includes(a),
              )"
              :key="action"
              :variant="action === 'approve' ? 'primary' : 'secondary'"
              :loading="busy === action"
              @click="act(action)"
            >
              {{ t(`knowledge.actions.${action}`) }}
            </AppButton>
          </div>
        </form>
      </section>
      <p v-else class="self-start rounded-lg border border-dashed border-stone-dark p-6 text-walnut-soft">
        {{ t('knowledge.pick') }}
      </p>
    </div>

    <section class="rounded-lg bg-white p-4 ring-1 ring-stone sm:p-6" aria-labelledby="search-test-title">
      <h2 id="search-test-title" class="text-xl">{{ t('knowledge.searchTitle') }}</h2>
      <p class="mt-1 text-sm text-walnut-soft">{{ t('knowledge.searchLead') }}</p>
      <form class="mt-3 flex flex-wrap gap-2" @submit.prevent="testSearch">
        <input
          v-model="query.q"
          :aria-label="t('knowledge.searchLabel')"
          :placeholder="t('knowledge.searchLabel')"
          class="min-h-11 min-w-0 flex-1 basis-full rounded-md sm:basis-auto border border-stone-dark bg-white px-3"
        />
        <select
          v-model="query.lang"
          :aria-label="t('knowledge.fields.locale')"
          class="min-h-11 rounded-md border border-stone-dark bg-white px-3"
        >
          <option value="sq">{{ t('language.sq') }}</option>
          <option value="en">{{ t('language.en') }}</option>
        </select>
        <AppButton type="submit" variant="secondary" :loading="busy === 'search'"
          ><Search class="size-4" aria-hidden="true" />{{ t('knowledge.searchButton') }}</AppButton
        >
      </form>
      <p v-if="hits && !hits.length" class="mt-3 text-walnut-soft">{{ t('knowledge.noHits') }}</p>
      <ol v-else-if="hits" class="mt-3 space-y-2">
        <li v-for="(hit, i) in hits" :key="i" class="rounded-md border border-stone p-3">
          <p class="flex flex-wrap justify-between gap-2 text-sm">
            <span class="font-medium">{{ hit.title }}</span>
            <span class="tabular-nums text-walnut-soft"
              >{{ t(`knowledge.kind.${hit.kind}`) }} · {{ hit.score.toFixed(2) }}</span
            >
          </p>
          <p class="mt-1 line-clamp-3 text-sm whitespace-pre-line text-walnut-soft">{{ hit.content }}</p>
        </li>
      </ol>
    </section>
  </div>
</template>
