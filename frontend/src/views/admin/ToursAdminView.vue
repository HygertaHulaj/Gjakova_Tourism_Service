<script setup lang="ts">
/**
 * Official guided tours for staff: list, then edit texts, timing and stops of the selected tour. Editors save and
 * submit; a different approver publishes. Visitors keep seeing the last approved version while edits are pending.
 */
import { ArrowDown, ArrowUp, Plus, Trash2 } from 'lucide-vue-next'
import { computed, reactive, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import AppButton from '@/components/ui/AppButton.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { useAsync } from '@/composables/useAsync'
import { useNotifications } from '@/composables/useNotifications'
import { adminPlacesApi } from '@/services/adminPlacesApi'
import { toApiError, type ApiError } from '@/services/http'
import { toursApi, type AdminTour, type TourStopIn, type TourText } from '@/services/toursApi'
import { useAuthStore } from '@/stores/auth'
import { useRevealOnNarrow } from '@/composables/useRevealOnNarrow'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const { notify } = useNotifications()
const auth = useAuthStore()
const canEdit = computed(() => auth.can('places.edit'))
const list = useAsync(() => toursApi.adminList())
const places = useAsync(async () => (await adminPlacesApi.list({ size: 100 })).items)
const selectedId = computed(() => (typeof route.query.id === 'string' ? route.query.id : null))
const tour = ref<AdminTour | null>(null)
const loadError = ref<ApiError | null>(null)
const editor = useRevealOnNarrow('editorEl')
const error = ref<ApiError | null>(null)
const busy = ref<string | null>(null)
const note = ref('')
const form = reactive<{
  min: number | null
  max: number | null
  texts: Record<'sq' | 'en', TourText>
  stops: TourStopIn[]
}>({ min: null, max: null, texts: { sq: blank(), en: blank() }, stops: [] })

function blank(): TourText {
  return { title: '', summary: '', description: null }
}
function fill(data: AdminTour) {
  tour.value = data
  form.min = data.min_minutes
  form.max = data.max_minutes
  form.texts = { sq: { ...blank(), ...data.translations.sq }, en: { ...blank(), ...data.translations.en } }
  form.stops = data.stops.map((s) => ({
    place_id: s.place_id,
    name_sq: s.name_sq,
    name_en: s.name_en,
    location_sq: s.location_sq,
    location_en: s.location_en,
    highlights_sq: s.highlights_sq,
    highlights_en: s.highlights_en,
    start_minute: s.start_minute,
    planned_minutes: s.planned_minutes,
    outside_city: s.outside_city,
    missing_info: s.missing_info,
  }))
}
async function load(id: string | null) {
  tour.value = null
  loadError.value = null
  if (!id) return
  try {
    fill(await toursApi.adminGet(id))
    void editor.reveal()
  } catch (caught) {
    loadError.value = toApiError(caught)
  }
}
watch(selectedId, (id) => void load(id), { immediate: true })

function move(index: number, step: number) {
  const target = index + step
  if (target < 0 || target >= form.stops.length) return
  const [item] = form.stops.splice(index, 1)
  form.stops.splice(target, 0, item!)
}
function addStop() {
  form.stops.push({
    place_id: null, name_sq: '', name_en: '', location_sq: null, location_en: null, highlights_sq: null,
    highlights_en: null, start_minute: null, planned_minutes: null, outside_city: false, missing_info: null,
  }) // prettier-ignore
}
const nullable = (v: string | null) => (v && v.trim() ? v.trim() : null)

async function run(key: string, work: () => Promise<AdminTour>, done: string) {
  if (busy.value) return
  busy.value = key
  error.value = null
  try {
    fill(await work())
    notify('success', done)
    await list.run()
  } catch (caught) {
    error.value = toApiError(caught)
  } finally {
    busy.value = null
  }
}
function save() {
  const current = tour.value
  if (!current) return
  const translations = Object.fromEntries(
    (['sq', 'en'] as const)
      .filter((l) => form.texts[l].title.trim() && form.texts[l].summary.trim())
      .map((l) => [l, { ...form.texts[l], description: nullable(form.texts[l].description) }]),
  )
  const stops = form.stops.map((s) => ({
    ...s,
    location_sq: nullable(s.location_sq), location_en: nullable(s.location_en),
    highlights_sq: nullable(s.highlights_sq), highlights_en: nullable(s.highlights_en),
    missing_info: nullable(s.missing_info),
    start_minute: typeof s.start_minute === 'number' ? s.start_minute : null,
    planned_minutes: typeof s.planned_minutes === 'number' ? s.planned_minutes : null,
  })) // prettier-ignore
  void run(
    'save',
    () => toursApi.save(current.id, { revision: current.revision, min_minutes: form.min || null, max_minutes: form.max || null, translations, stops }), // prettier-ignore
    t('toursAdmin.saved'),
  )
}
function act(action: string) {
  const current = tour.value
  if (!current) return
  void run(
    action,
    () => toursApi.act(current.id, action, current.revision, note.value.trim() || null),
    t('toursAdmin.done.' + action),
  )
  note.value = ''
}
const blocking = computed(() => tour.value?.issues.filter((i) => i.severity === 'blocking') ?? [])
const input = 'min-h-11 w-full rounded-md border border-stone-dark bg-white px-3'
</script>

<template>
  <div class="space-y-6">
    <header>
      <h1 class="text-3xl">{{ t('toursAdmin.title') }}</h1>
      <p class="mt-1 max-w-3xl text-walnut-soft">{{ t('toursAdmin.lead') }}</p>
    </header>
    <ErrorState v-if="list.error.value" :error="list.error.value" retryable @retry="list.run" />
    <LoadingState v-else-if="list.loading.value && !list.data.value" />
    <div v-else class="grid gap-6 lg:grid-cols-[18rem_minmax(0,1fr)]">
      <nav :aria-label="t('toursAdmin.list')">
        <p v-if="!list.data.value?.length" class="text-walnut-soft">{{ t('toursAdmin.empty') }}</p>
        <ul class="divide-y divide-stone rounded-lg bg-white ring-1 ring-stone">
          <li v-for="item in list.data.value ?? []" :key="item.id">
            <button
              type="button"
              class="block w-full p-3 text-left hover:bg-limestone"
              :class="item.id === selectedId ? 'bg-limestone' : ''"
              :aria-current="item.id === selectedId ? 'true' : undefined"
              @click="router.replace({ query: { id: item.id } })"
            >
              <span class="block font-medium">{{ item.title }}</span>
              <span class="mt-1 block text-sm text-walnut-soft">
                {{ t('toursAdmin.status.' + item.status) }} ·
                {{ t('tours.stopsCount', { n: item.stops }, item.stops) }}
                <template v-if="item.stops_missing_place">
                  · {{ t('toursAdmin.withoutPlace', { n: item.stops_missing_place }) }}</template
                >
                <template v-if="item.has_unpublished_changes">
                  · {{ t('toursAdmin.unpublishedChanges') }}</template
                >
              </span>
            </button>
          </li>
        </ul>
      </nav>

      <ErrorState v-if="loadError" :error="loadError" />
      <p
        v-else-if="!tour"
        class="self-start rounded-lg border border-dashed border-stone-dark p-6 text-walnut-soft"
      >
        {{ t('toursAdmin.pick') }}
      </p>
      <section
        v-else
        ref="editorEl"
        class="scroll-mt-20 space-y-5 rounded-lg bg-white p-4 ring-1 ring-stone sm:p-6"
        :aria-label="t('toursAdmin.editor')"
      >
        <p class="flex flex-wrap gap-2 text-sm">
          <span class="rounded bg-limestone-deep px-2 py-0.5 font-semibold">{{
            t('toursAdmin.status.' + tour.status)
          }}</span>
          <span v-if="tour.has_unpublished_changes" class="rounded bg-ochre-light px-2 py-0.5">{{
            t('toursAdmin.unpublishedChanges')
          }}</span>
          <span class="text-walnut-soft">{{ t('toursAdmin.revision', { n: tour.revision }) }}</span>
        </p>
        <p v-if="tour.review_note" class="rounded-md bg-ochre-light px-3 py-2 text-sm">
          {{ tour.review_note }}
        </p>
        <ul v-if="tour.issues.length" class="space-y-1 text-sm">
          <li
            v-for="(issue, i) in tour.issues"
            :key="i"
            :class="issue.severity === 'blocking' ? 'text-danger' : 'text-walnut-soft'"
          >
            {{ t('toursAdmin.issue.' + issue.code, { n: issue.stop ?? '' }) }}
          </li>
        </ul>

        <fieldset :disabled="!canEdit || !tour.allowed_actions.includes('edit')" class="space-y-5">
          <div class="grid gap-4 md:grid-cols-2">
            <div v-for="lang in ['sq', 'en'] as const" :key="lang" class="space-y-2">
              <p class="font-semibold">{{ t('language.' + lang) }}</p>
              <label class="flex flex-col gap-1 text-sm"
                >{{ t('toursAdmin.fields.title')
                }}<input v-model="form.texts[lang].title" maxlength="200" :class="input"
              /></label>
              <label class="flex flex-col gap-1 text-sm"
                >{{ t('toursAdmin.fields.summary')
                }}<textarea
                  v-model="form.texts[lang].summary"
                  maxlength="400"
                  rows="2"
                  class="rounded-md border border-stone-dark p-2"
                />
              </label>
            </div>
          </div>
          <div class="flex flex-wrap gap-4">
            <label class="flex flex-col gap-1 text-sm"
              >{{ t('toursAdmin.fields.min')
              }}<input
                v-model.number="form.min"
                type="number"
                min="1"
                max="1440"
                class="min-h-11 w-32 rounded-md border border-stone-dark px-3"
            /></label>
            <label class="flex flex-col gap-1 text-sm"
              >{{ t('toursAdmin.fields.max')
              }}<input
                v-model.number="form.max"
                type="number"
                min="1"
                max="1440"
                class="min-h-11 w-32 rounded-md border border-stone-dark px-3"
            /></label>
          </div>

          <div>
            <h2 class="text-xl">{{ t('toursAdmin.stops') }}</h2>
            <ol class="mt-2 space-y-3">
              <li v-for="(stop, i) in form.stops" :key="i" class="rounded-md border border-stone p-3">
                <div class="flex flex-wrap items-center justify-between gap-2">
                  <p class="font-semibold">{{ t('toursAdmin.stopN', { n: i + 1 }) }}</p>
                  <div class="flex gap-1">
                    <button
                      type="button"
                      class="flex size-11 items-center justify-center rounded hover:bg-limestone-deep"
                      :aria-label="t('toursAdmin.moveUp')"
                      @click="move(i, -1)"
                    >
                      <ArrowUp class="size-4" aria-hidden="true" />
                    </button>
                    <button
                      type="button"
                      class="flex size-11 items-center justify-center rounded hover:bg-limestone-deep"
                      :aria-label="t('toursAdmin.moveDown')"
                      @click="move(i, 1)"
                    >
                      <ArrowDown class="size-4" aria-hidden="true" />
                    </button>
                    <button
                      type="button"
                      class="flex size-11 items-center justify-center rounded text-danger hover:bg-danger-light"
                      :aria-label="t('toursAdmin.remove')"
                      @click="form.stops.splice(i, 1)"
                    >
                      <Trash2 class="size-4" aria-hidden="true" />
                    </button>
                  </div>
                </div>
                <div class="mt-2 grid gap-2 md:grid-cols-2">
                  <label class="flex flex-col gap-1 text-sm"
                    >{{ t('toursAdmin.fields.nameSq')
                    }}<input v-model="stop.name_sq" maxlength="200" :class="input"
                  /></label>
                  <label class="flex flex-col gap-1 text-sm"
                    >{{ t('toursAdmin.fields.nameEn')
                    }}<input v-model="stop.name_en" maxlength="200" :class="input"
                  /></label>
                  <label class="flex flex-col gap-1 text-sm md:col-span-2"
                    >{{ t('toursAdmin.fields.place') }}
                    <select v-model="stop.place_id" :class="input">
                      <option :value="null">{{ t('toursAdmin.noPlace') }}</option>
                      <option v-for="p in places.data.value ?? []" :key="p.id" :value="p.id">
                        {{ p.name }} ({{ p.slug }})
                      </option>
                    </select>
                  </label>
                  <label class="flex flex-col gap-1 text-sm"
                    >{{ t('toursAdmin.fields.start')
                    }}<input
                      v-model.number="stop.start_minute"
                      type="number"
                      min="0"
                      max="1440"
                      :class="input"
                  /></label>
                  <label class="flex flex-col gap-1 text-sm"
                    >{{ t('toursAdmin.fields.minutes')
                    }}<input
                      v-model.number="stop.planned_minutes"
                      type="number"
                      min="1"
                      max="600"
                      :class="input"
                  /></label>
                  <label class="flex flex-col gap-1 text-sm"
                    >{{ t('toursAdmin.fields.highlightsSq')
                    }}<textarea
                      v-model="stop.highlights_sq"
                      rows="2"
                      class="rounded-md border border-stone-dark p-2"
                    />
                  </label>
                  <label class="flex flex-col gap-1 text-sm"
                    >{{ t('toursAdmin.fields.highlightsEn')
                    }}<textarea
                      v-model="stop.highlights_en"
                      rows="2"
                      class="rounded-md border border-stone-dark p-2"
                    />
                  </label>
                  <label class="flex flex-col gap-1 text-sm md:col-span-2"
                    >{{ t('toursAdmin.fields.missing')
                    }}<input v-model="stop.missing_info" maxlength="2000" :class="input"
                  /></label>
                  <label class="flex min-h-11 items-center gap-2 text-sm"
                    ><input v-model="stop.outside_city" type="checkbox" class="size-5" />{{
                      t('tours.outsideCity')
                    }}</label
                  >
                </div>
              </li>
            </ol>
            <AppButton class="mt-3" variant="secondary" @click="addStop"
              ><Plus class="size-4" aria-hidden="true" />{{ t('toursAdmin.addStop') }}</AppButton
            >
          </div>
        </fieldset>

        <ErrorState v-if="error" :error="error" />
        <label v-if="tour.allowed_actions.includes('return')" class="flex flex-col gap-1 text-sm"
          >{{ t('toursAdmin.note') }}<input v-model="note" maxlength="2000" :class="input"
        /></label>
        <div class="flex flex-wrap gap-2">
          <AppButton
            v-if="canEdit && tour.allowed_actions.includes('edit')"
            :loading="busy === 'save'"
            @click="save"
            >{{ t('toursAdmin.save') }}</AppButton
          >
          <AppButton
            v-for="action in ['submit', 'approve', 'return', 'archive', 'restore'].filter((a) =>
              tour!.allowed_actions.includes(a),
            )"
            :key="action"
            :variant="action === 'approve' || action === 'submit' ? 'primary' : 'secondary'"
            :loading="busy === action"
            :disabled="(action === 'submit' || action === 'approve') && blocking.length > 0"
            @click="act(action)"
            >{{ t('toursAdmin.action.' + action) }}</AppButton
          >
        </div>
      </section>
    </div>
  </div>
</template>
