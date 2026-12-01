<script setup lang="ts">
import { computed, defineAsyncComponent, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import AppButton from '@/components/ui/AppButton.vue'
import EventTimeField from '@/components/admin/EventTimeField.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { useAsync } from '@/composables/useAsync'
import { useConfirmation } from '@/composables/useConfirmation'
import { useNotifications } from '@/composables/useNotifications'
import { useUnsavedChanges } from '@/composables/useUnsavedChanges'
import type { LatLng } from '@/map/geo'
import { adminPlacesApi } from '@/services/adminPlacesApi'
import {
  eventCategories,
  eventDate,
  eventsApi,
  type AdminEvent,
  type EventInput,
  type EventSummary,
  type EventText,
} from '@/services/eventsApi'
import { toApiError, type ApiError } from '@/services/http'
import { useAuthStore } from '@/stores/auth'

const LeafletMap = defineAsyncComponent(() => import('@/components/map/LeafletMap.vue'))
const { t, locale } = useI18n()
const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const { confirm } = useConfirmation()
const { notify } = useNotifications()
const canEdit = computed(() => auth.can('events.edit'))
const canReview = computed(() => auth.can('events.review'))
const isQueue = computed(() => route.name === 'admin-events')
const id = computed(() => (typeof route.params.id === 'string' ? route.params.id : undefined))
const editable = computed(() => canEdit.value && (!id.value || item.value?.status === 'draft'))
const statuses = [
  'draft',
  'submitted',
  'under_review',
  'returned',
  'approved',
  'rejected',
  'unpublished',
  'cancelled',
]
const languages = ['sq', 'en'] as const
const status = ref(
  typeof route.query.status === 'string' && statuses.includes(route.query.status) ? route.query.status : '',
)
const category = ref('')
const searchInput = ref('')
const searchTerm = ref('')
const page = ref(1)
const queue = useAsync(
  () =>
    eventsApi.queue(page.value, {
      status: status.value || undefined,
      category: category.value || undefined,
      q: searchTerm.value || undefined,
    }),
  { immediate: false },
)
const detail = useAsync(() => eventsApi.adminDetail(id.value ?? ''), { immediate: false })
const item = ref<AdminEvent | null>(null)
const note = ref('')
const busy = ref(false)
const actionError = ref<ApiError | null>(null)
const formMessage = ref('')
const file = ref<File | null>(null)
const credit = ref('')
const rights = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)
const placeSearch = ref('')
const places = useAsync(
  () => adminPlacesApi.list({ q: placeSearch.value || undefined, status: 'published' }),
  { immediate: false },
)
const parentSearch = ref('')
const parents = useAsync(() => eventsApi.queue(1, { q: parentSearch.value || undefined }), {
  immediate: false,
})
const parentOptions = computed(() => (parents.data.value ?? []).filter((event) => event.id !== id.value))
const showPicker = ref(false)
const blankText = (): EventText => ({ title: '', summary: '', description: '', accessibility_notes: null })
const blank = (): EventInput => ({
  category: 'festival',
  start_at: '',
  end_at: '',
  timezone: 'Europe/Belgrade',
  venue: '',
  parent_event_id: null,
  place_id: null,
  latitude: null,
  longitude: null,
  organizer: '',
  contact: null,
  accessibility: 'unknown',
  free: false,
  price: null,
  verification_source: '',
  attendance: 'fixed',
  visit_minutes: null,
  windows: [],
  translations: {},
  is_demo: false,
  series: null,
})
const form = ref(blank())
const texts = ref({ sq: blankText(), en: blankText() })
const signature = () => JSON.stringify([form.value, texts.value])
const savedForm = ref(signature())
const dirty = computed(() => editable.value && signature() !== savedForm.value)
const canDiscard = useUnsavedChanges(dirty)
const point = computed(() =>
  typeof form.value.latitude === 'number' && typeof form.value.longitude === 'number'
    ? { latitude: form.value.latitude, longitude: form.value.longitude }
    : null,
)
const actions = computed(() => {
  const current = item.value
  if (!current) return []
  const available: string[] = []
  if (canEdit.value) {
    if (current.status === 'draft') available.push('submit')
    if (statuses.slice(3).includes(current.status)) available.push('revise')
  }
  if (canReview.value) {
    if (current.status === 'submitted') available.push('begin-review')
    if (current.status === 'under_review') available.push('approve', 'return', 'reject')
    if (current.published_version) available.push('unpublish', 'cancel')
  }
  return available
})

function assign(event: AdminEvent | null) {
  item.value = event
  form.value = event ? (JSON.parse(JSON.stringify(event.data)) as EventInput) : blank()
  texts.value = {
    sq: { ...blankText(), ...form.value.translations.sq },
    en: { ...blankText(), ...form.value.translations.en },
  }
  savedForm.value = signature()
  formMessage.value = ''
}

watch([status, category, searchTerm], () => {
  page.value = 1
})
watch(
  [isQueue, status, category, searchTerm, page],
  () => {
    if (isQueue.value) void queue.run()
  },
  { immediate: true },
)
watch(
  [id, isQueue],
  () => {
    assign(null)
    note.value = ''
    actionError.value = null
    showPicker.value = false
    file.value = null
    credit.value = ''
    rights.value = false
    if (id.value) void detail.run()
  },
  { immediate: true },
)
watch(detail.data, (event) => {
  if (event?.id === id.value) assign(event)
})

async function perform(
  operation: () => Promise<AdminEvent>,
  { refreshFields = true, message = t('events.saved') } = {},
) {
  if (busy.value) return
  busy.value = true
  actionError.value = null
  try {
    const response = await operation()
    if (refreshFields) assign(response)
    else item.value = response
    if (!id.value) await router.replace({ name: 'admin-event', params: { id: response.id } })
    note.value = ''
    notify('success', message)
    return true
  } catch (error) {
    actionError.value = toApiError(error)
    return false
  } finally {
    busy.value = false
  }
}

function save() {
  formMessage.value = ''
  const data = { ...form.value, translations: {} } as EventInput
  for (const lang of languages) {
    const mandatory = [texts.value[lang].title, texts.value[lang].summary, texts.value[lang].description]
    if (mandatory.some((field) => field.trim()) || texts.value[lang].accessibility_notes?.trim()) {
      if (!mandatory.every((field) => field.trim())) {
        formMessage.value = t('ux.translationIncomplete')
        return
      }
      data.translations[lang] = texts.value[lang]
    }
  }
  if (!Object.keys(data.translations).length) {
    formMessage.value = t('ux.translationNeeded')
    return
  }
  try {
    new Intl.DateTimeFormat(undefined, { timeZone: data.timezone })
  } catch {
    formMessage.value = t('ux.invalidTimeZone')
    return
  }
  if (
    !data.start_at ||
    !data.end_at ||
    Date.parse(data.end_at) <= Date.parse(data.start_at) ||
    (data.attendance === 'flexible' &&
      data.windows.some(
        (window) =>
          !window.start_at || !window.end_at || Date.parse(window.start_at) >= Date.parse(window.end_at),
      ))
  ) {
    formMessage.value = t('ux.scheduleInvalid')
    return
  }
  if (!data.place_id && !point.value) {
    formMessage.value = t('ux.locationRequired')
    return
  }
  data.place_id ||= null
  data.contact ||= null
  data.series = data.series?.trim() || null
  if (typeof data.latitude !== 'number') data.latitude = null
  if (typeof data.longitude !== 'number') data.longitude = null
  if (data.place_id) {
    data.latitude = null
    data.longitude = null
  }
  if (data.free || data.price === '') data.price = null
  if (data.attendance === 'fixed') {
    data.visit_minutes = null
    data.windows = []
  } else if (typeof data.visit_minutes !== 'number') {
    data.visit_minutes = null
  }
  void perform(() => eventsApi.save(id.value, item.value?.revision ?? 1, data))
}

async function changeStatus(action: string) {
  const current = item.value
  if (!current || busy.value) return
  if (dirty.value && !(await canDiscard())) return
  if (
    ['cancel', 'unpublish'].includes(action) &&
    !(await confirm({
      title: t('ux.confirmPublicationTitle'),
      message: t('ux.confirmPublicationBody'),
      confirmLabel: t('events.action.' + action),
    }))
  )
    return
  await perform(() => eventsApi.action(current.id, current.revision, action, note.value), {
    message: t(action === 'approve' ? 'ux.eventPublished' : 'ux.eventUpdated'),
  })
}

function pickLocation(point: LatLng) {
  form.value.latitude = point.latitude
  form.value.longitude = point.longitude
}

async function upload() {
  const current = item.value
  const photo = file.value
  if (!current || !photo) return
  if (
    await perform(() => eventsApi.upload(current, photo, credit.value, rights.value), {
      refreshFields: false,
      message: t('ux.imageUploaded'),
    })
  ) {
    file.value = null
    credit.value = ''
    rights.value = false
    if (fileInput.value) fileInput.value.value = ''
  }
}

async function remove(photo: string) {
  const current = item.value
  if (
    current &&
    !busy.value &&
    (await confirm({
      title: t('ux.removePhotoTitle'),
      message: t('ux.removePhotoBody'),
      confirmLabel: t('ux.confirmRemove'),
    }))
  ) {
    await perform(() => eventsApi.remove(current, photo), {
      refreshFields: false,
      message: t('ux.imageRemoved'),
    })
  }
}

function summaryTitle(event: EventSummary) {
  return event.titles[locale.value === 'sq' ? 'sq' : 'en'] ?? event.titles.sq ?? event.titles.en ?? event.slug
}

function title(event: AdminEvent) {
  const { sq, en } = event.data.translations
  return summaryTitle({
    ...event,
    ...event.data,
    titles: { sq: sq?.title, en: en?.title },
  })
}
</script>

<template>
  <section class="mx-auto max-w-6xl">
    <div class="mb-5 flex flex-wrap items-center justify-between gap-3">
      <h1 class="text-3xl">{{ isQueue ? t('events.title') : item ? title(item) : t('events.new') }}</h1>
      <AppButton v-if="isQueue && canEdit" :to="{ name: 'admin-event-new' }">{{ t('events.new') }}</AppButton>
      <AppButton v-else-if="!isQueue" :to="{ name: 'admin-events' }" variant="secondary">{{
        t('events.backQueue')
      }}</AppButton>
    </div>
    <template v-if="isQueue">
      <form class="mb-4 flex flex-wrap items-end gap-3" @submit.prevent="searchTerm = searchInput.trim()">
        <label class="grid gap-1"
          >{{ t('events.statusLabel') }}
          <select v-model="status" class="rounded border border-stone bg-white p-2">
            <option value="">{{ t('events.allStatuses') }}</option>
            <option v-for="code in statuses" :key="code" :value="code">
              {{ t('events.status.' + code) }}
            </option>
          </select>
        </label>
        <label class="grid gap-1"
          >{{ t('events.fields.category') }}
          <select v-model="category" class="rounded border border-stone bg-white p-2">
            <option value="">{{ t('events.allCategories') }}</option>
            <option v-for="code in eventCategories" :key="code" :value="code">
              {{ t('events.category.' + code) }}
            </option>
          </select>
        </label>
        <label class="grid gap-1"
          >{{ t('events.search') }}
          <input v-model="searchInput" maxlength="200" class="rounded border border-stone bg-white p-2" />
        </label>
        <AppButton type="submit" variant="secondary">{{ t('events.search') }}</AppButton>
      </form>
      <LoadingState v-if="queue.loading.value" />
      <ErrorState v-else-if="queue.error.value" :error="queue.error.value" retryable @retry="queue.run" />
      <ul
        v-else-if="queue.data.value?.length"
        class="divide-y divide-stone rounded-lg border border-stone bg-white"
      >
        <li
          v-for="event in queue.data.value"
          :key="event.id"
          class="flex flex-wrap items-center justify-between gap-2 p-4"
        >
          <RouterLink
            :to="{ name: 'admin-event', params: { id: event.id } }"
            class="font-medium text-erenik underline"
            >{{ summaryTitle(event) }}</RouterLink
          >
          <span
            >{{ t('events.status.' + event.status) }} ·
            {{ eventDate(event.start_at, locale, event.timezone) }}</span
          >
        </li>
      </ul>
      <p v-else role="status">{{ t('events.emptyQueue') }}</p>
      <div v-if="page > 1 || queue.data.value?.length === 20" class="mt-4 flex gap-2">
        <AppButton variant="secondary" :disabled="page === 1 || queue.loading.value" @click="page--">{{
          t('events.previous')
        }}</AppButton>
        <AppButton
          variant="secondary"
          :disabled="queue.data.value?.length !== 20 || queue.loading.value"
          @click="page++"
          >{{ t('events.next') }}</AppButton
        >
      </div>
    </template>
    <LoadingState v-else-if="id && detail.loading.value" />
    <ErrorState
      v-else-if="id && detail.error.value"
      :error="detail.error.value"
      retryable
      @retry="detail.run"
    />
    <template v-else-if="!id || item">
      <div v-if="item" class="mb-5 flex flex-wrap gap-3 text-sm">
        <span class="rounded bg-erenik-light px-3 py-1 font-medium">{{
          t('events.status.' + item.status)
        }}</span>
        <span v-if="item.published_version" class="px-3 py-1">{{ t('ux.published') }}</span>
      </div>
      <ErrorState v-if="actionError" class="mb-4" :error="actionError" />
      <form class="space-y-5" @submit.prevent="save">
        <fieldset :disabled="!editable || busy" class="space-y-5">
          <p v-if="editable" class="text-sm text-walnut-soft">{{ t('ux.requiredHint') }}</p>
          <fieldset class="event-panel">
            <legend>{{ t('events.schedule') }}</legend>
            <div class="event-grid">
              <label
                >{{ t('events.parent')
                }}<select v-model="form.parent_event_id">
                  <option :value="null">{{ t('events.noParent') }}</option>
                  <option
                    v-if="
                      form.parent_event_id &&
                      !parentOptions.some((event) => event.id === form.parent_event_id)
                    "
                    :value="form.parent_event_id"
                  >
                    {{ t('events.savedParent') }}
                  </option>
                  <option v-for="event in parentOptions" :key="event.id" :value="event.id">
                    {{ summaryTitle(event) }}
                  </option>
                </select></label
              >
              <div v-if="editable" class="flex flex-wrap items-end gap-2">
                <label>{{ t('events.search') }}<input v-model="parentSearch" maxlength="200" /></label>
                <AppButton variant="secondary" :loading="parents.loading.value" @click="parents.run">{{
                  t('events.search')
                }}</AppButton>
              </div>
            </div>
            <ErrorState v-if="parents.error.value" class="mt-2" :error="parents.error.value" />
            <div class="event-grid mt-3">
              <label
                >{{ t('events.fields.category')
                }}<select v-model="form.category">
                  <option v-for="code in eventCategories" :key="code" :value="code">
                    {{ t('events.category.' + code) }}
                  </option>
                </select></label
              >
              <EventTimeField
                v-model="form.start_at"
                :label="t('events.fields.start_at')"
                :timezone="form.timezone"
              />
              <EventTimeField
                v-model="form.end_at"
                :label="t('events.fields.end_at')"
                :timezone="form.timezone"
              />
            </div>
            <p class="mt-2 text-sm text-walnut-soft">{{ t('ux.fixedTimeHint') }}</p>
            <details class="mt-2">
              <summary class="cursor-pointer text-sm text-erenik">{{ t('ux.advancedTime') }}</summary>
              <label class="mt-2 max-w-xs"
                >{{ t('events.fields.timezone') }}<input v-model.trim="form.timezone" maxlength="80" required
              /></label>
            </details>
            <div class="event-grid mt-3">
              <label
                >{{ t('events.fields.attendance')
                }}<select v-model="form.attendance">
                  <option value="fixed">{{ t('events.fixed') }}</option>
                  <option value="flexible">{{ t('events.flexible') }}</option>
                </select></label
              >
              <label v-if="form.attendance === 'flexible'"
                >{{ t('events.fields.visit_minutes')
                }}<input v-model.number="form.visit_minutes" type="number" min="5" max="720" required
              /></label>
            </div>
            <template v-if="form.attendance === 'flexible'">
              <div v-for="(window, index) in form.windows" :key="index" class="event-grid mt-3">
                <EventTimeField
                  v-model="window.start_at"
                  :label="t('events.fields.start_at')"
                  :timezone="form.timezone"
                />
                <EventTimeField
                  v-model="window.end_at"
                  :label="t('events.fields.end_at')"
                  :timezone="form.timezone"
                />
                <AppButton v-if="editable" variant="quiet" @click="form.windows.splice(index, 1)">{{
                  t('events.removeWindow')
                }}</AppButton>
              </div>
              <AppButton
                v-if="editable && form.windows.length < 60"
                variant="quiet"
                @click="form.windows.push({ start_at: '', end_at: '' })"
                >{{ t('events.addWindow') }}</AppButton
              >
            </template>
          </fieldset>
          <fieldset class="event-panel">
            <legend>{{ t('events.location') }}</legend>
            <div class="event-grid">
              <label>
                <span
                  >{{ t('events.fields.venue') }}<span aria-hidden="true" class="ms-1 after:content-['*']"
                /></span>
                <input v-model="form.venue" maxlength="200" required />
              </label>
              <label
                >{{ t('events.fields.place_id')
                }}<select v-model="form.place_id">
                  <option :value="null">{{ t('events.useCoordinates') }}</option>
                  <option
                    v-if="
                      form.place_id && !places.data.value?.items.some((place) => place.id === form.place_id)
                    "
                    :value="form.place_id"
                  >
                    {{ t('events.savedPlace') }}
                  </option>
                  <option v-for="place in places.data.value?.items" :key="place.id" :value="place.id">
                    {{ place.name }}
                  </option>
                </select></label
              >
            </div>
            <div v-if="editable" class="mt-3 flex flex-wrap items-end gap-2">
              <label>{{ t('events.placeSearch') }}<input v-model="placeSearch" maxlength="100" /></label>
              <AppButton variant="secondary" :loading="places.loading.value" @click="places.run">{{
                t('events.findPlaces')
              }}</AppButton>
            </div>
            <ErrorState v-if="places.error.value" class="mt-2" :error="places.error.value" />
            <p v-if="point && !form.place_id" class="mt-3 text-sm text-erenik">
              {{ t('ux.locationSelected') }}
            </p>
            <details v-if="editable && !form.place_id" class="mt-3">
              <summary class="cursor-pointer text-sm text-erenik">{{ t('ux.advancedLocation') }}</summary>
              <div class="event-grid mt-2">
                <label
                  >{{ t('events.fields.latitude')
                  }}<input v-model.number="form.latitude" type="number" step="any" min="-90" max="90"
                /></label>
                <label
                  >{{ t('events.fields.longitude')
                  }}<input v-model.number="form.longitude" type="number" step="any" min="-180" max="180"
                /></label>
              </div>
            </details>
            <AppButton
              v-if="editable && !form.place_id"
              variant="quiet"
              :aria-pressed="showPicker"
              @click="showPicker = !showPicker"
              >{{ t('events.pickLocation') }}</AppButton
            >
            <LeafletMap
              v-if="showPicker && !form.place_id"
              class="mt-2 h-72 overflow-hidden rounded-lg"
              :markers="[]"
              :selected="null"
              :user="null"
              :label="t('events.mapLabel')"
              :you-are-here="t('map.youAreHere')"
              picker
              :point="point"
              @point="pickLocation"
            />
          </fieldset>
          <fieldset class="event-panel">
            <legend>{{ t('events.details') }}</legend>
            <div class="event-grid">
              <label>
                <span
                  >{{ t('events.fields.organizer')
                  }}<span aria-hidden="true" class="ms-1 after:content-['*']"
                /></span>
                <input v-model="form.organizer" maxlength="200" required />
              </label>
              <label>{{ t('events.fields.contact') }}<input v-model="form.contact" maxlength="254" /></label>
              <label
                >{{ t('events.fields.accessibility')
                }}<select v-model="form.accessibility">
                  <option v-for="code in ['unknown', 'yes', 'limited', 'no']" :key="code" :value="code">
                    {{ t('events.access.' + code) }}
                  </option>
                </select></label
              >
              <label
                >{{ t('events.fields.price')
                }}<input
                  v-model.number="form.price"
                  type="number"
                  min="0"
                  max="999999.99"
                  step="0.01"
                  :disabled="form.free"
              /></label>
              <label class="event-check"
                ><input v-model="form.free" type="checkbox" />{{ t('events.fields.free') }}</label
              >
              <label class="event-check"
                ><input v-model="form.is_demo" type="checkbox" />{{ t('events.fields.is_demo') }}</label
              >
              <label class="sm:col-span-2"
                >{{ t('events.fields.verification_source')
                }}<input v-model="form.verification_source" maxlength="500"
              /></label>
              <label class="sm:col-span-2"
                >{{ t('festival.seriesField')
                }}<input
                  v-model="form.series"
                  maxlength="120"
                  pattern="[a-z0-9]+(-[a-z0-9]+)*"
                  placeholder="ditet-e-nentorit"
                  aria-describedby="series-hint"
                /><span id="series-hint" class="text-sm font-normal text-walnut-soft">{{
                  t('festival.seriesHint')
                }}</span></label
              >
            </div>
          </fieldset>
          <div class="grid gap-5 lg:grid-cols-2">
            <fieldset v-for="lang in languages" :key="lang" class="event-panel space-y-3">
              <legend>{{ t('events.language.' + lang) }}</legend>
              <label
                >{{ t('events.fields.title') }}<input v-model="texts[lang].title" maxlength="200"
              /></label>
              <label
                >{{ t('events.fields.summary')
                }}<textarea v-model="texts[lang].summary" rows="2" maxlength="300" />
              </label>
              <label
                >{{ t('events.fields.description')
                }}<textarea v-model="texts[lang].description" rows="4" maxlength="10000" />
              </label>
              <label
                >{{ t('events.fields.accessibility_notes')
                }}<textarea v-model="texts[lang].accessibility_notes" rows="2" maxlength="1000" />
              </label>
            </fieldset>
          </div>
          <div v-if="editable" class="flex flex-wrap items-center gap-3">
            <AppButton type="submit" :loading="busy">{{ t('events.saveDraft') }}</AppButton>
            <AppButton variant="secondary" :to="{ name: 'admin-events' }">{{ t('ux.goBack') }}</AppButton>
          </div>
          <p v-if="formMessage" role="alert" class="text-sm font-medium text-danger">{{ formMessage }}</p>
        </fieldset>
      </form>
      <section v-if="item" class="event-panel mt-6">
        <h2 class="mb-3 text-xl">{{ t('events.photos') }}</h2>
        <ul v-if="item.images.length" class="mb-4 grid gap-4 sm:grid-cols-3">
          <li v-for="photo in item.images" :key="photo.id">
            <img
              :src="eventsApi.preview(item.id, photo.id)"
              alt=""
              loading="lazy"
              class="aspect-video w-full rounded object-cover"
            />
            <p class="my-1 text-sm">
              {{ t('events.photoCredit', { credit: photo.credit }) }} ·
              {{ t(photo.rights_confirmed ? 'events.rightsConfirmed' : 'events.rightsPending') }}
            </p>
            <AppButton v-if="editable" variant="quiet" :disabled="busy" @click="remove(photo.id)">{{
              t('events.removePhoto')
            }}</AppButton>
          </li>
        </ul>
        <form v-if="editable" class="event-grid items-end" @submit.prevent="upload">
          <label
            >{{ t('events.photoFile')
            }}<input
              ref="fileInput"
              type="file"
              accept="image/jpeg,image/png,image/webp"
              required
              @change="file = ($event.target as HTMLInputElement).files?.[0] ?? null"
          /></label>
          <label>{{ t('events.credit') }}<input v-model="credit" maxlength="200" required /></label>
          <label class="event-check"
            ><input v-model="rights" type="checkbox" />{{ t('events.confirmRights') }}</label
          >
          <AppButton type="submit" variant="secondary" :disabled="busy || !file">{{
            t('events.uploadPhoto')
          }}</AppButton>
        </form>
      </section>
      <section v-if="item && actions.length" class="event-panel mt-6">
        <h2 class="mb-3 text-xl">{{ t('events.workflow') }}</h2>
        <label v-if="canReview"
          >{{ t('events.reviewNote') }}<textarea v-model="note" rows="3" maxlength="2000" />
        </label>
        <p v-if="item.status === 'draft'" class="mb-2 text-sm text-walnut-soft">
          {{ t('events.submitHint') }}
        </p>
        <div class="mt-3 flex flex-wrap gap-2">
          <AppButton
            v-for="action in actions"
            :key="action"
            :variant="action === 'submit' || action === 'approve' ? 'primary' : 'secondary'"
            :disabled="busy"
            @click="changeStatus(action)"
            >{{ t('events.action.' + action) }}</AppButton
          >
        </div>
      </section>
      <div v-if="item" class="mt-6 grid gap-5 lg:grid-cols-2">
        <section class="event-panel">
          <h2 class="mb-3 text-xl">{{ t('events.versions') }}</h2>
          <ul class="space-y-2">
            <li v-for="version in item.versions" :key="version.number">
              {{ version.titles[locale === 'sq' ? 'sq' : 'en'] ?? version.titles.sq ?? version.titles.en }}
              <span class="block text-sm text-walnut-soft">{{
                version.approved_at
                  ? t('ux.reviewedOn', { date: eventDate(version.approved_at, locale, item.data.timezone) })
                  : eventDate(version.created_at, locale, item.data.timezone)
              }}</span>
            </li>
          </ul>
        </section>
        <section class="event-panel">
          <h2 class="mb-3 text-xl">{{ t('events.history') }}</h2>
          <ul class="space-y-3">
            <li v-for="entry in item.history" :key="entry.id">
              {{ t('events.action.' + entry.action) }} ·
              {{ eventDate(entry.created_at, locale, item.data.timezone) }}
              <p v-if="entry.note" class="whitespace-pre-line break-words text-sm text-walnut-soft">
                {{ entry.note }}
              </p>
            </li>
          </ul>
        </section>
      </div>
    </template>
  </section>
</template>

<style scoped>
@reference "../../assets/main.css";

.event-panel {
  @apply min-w-0 rounded-lg border border-stone bg-white p-4;
}
.event-panel legend {
  @apply px-1 font-semibold;
}
.event-grid {
  @apply grid gap-3 sm:grid-cols-2;
}
.event-panel :deep(label) {
  @apply grid min-w-0 gap-1 text-sm font-medium;
}
.event-panel :deep(input:not([type='checkbox'])),
.event-panel :deep(select),
.event-panel :deep(textarea) {
  @apply min-w-0 rounded border border-stone bg-white p-2 text-base disabled:bg-limestone;
}
.event-panel .event-check {
  @apply flex items-center gap-2;
}
</style>
