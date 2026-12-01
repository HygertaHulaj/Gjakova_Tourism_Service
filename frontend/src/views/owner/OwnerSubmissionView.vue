<script setup lang="ts">
import { computed, defineAsyncComponent, ref, watch } from 'vue'
import { MapPin, Upload } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import OpeningHoursEditor from '@/components/admin/OpeningHoursEditor.vue'
import AppButton from '@/components/ui/AppButton.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { useAsync } from '@/composables/useAsync'
import { useConfirmation } from '@/composables/useConfirmation'
import { useNotifications } from '@/composables/useNotifications'
import { useUnsavedChanges } from '@/composables/useUnsavedChanges'
import type { LatLng } from '@/map/geo'
import { ApiError, toApiError } from '@/services/http'
import { ownerApi } from '@/services/ownerApi'
import { useOwnerAuth } from '@/stores/ownerAuth'
import type { BusinessDraft, Submission, SubmissionVersion } from '@/types/owner'
import { formatDateTime } from '@/utils/format'
import { hoursBody } from '@/utils/placeForm'

const LeafletMap = defineAsyncComponent(() => import('@/components/map/LeafletMap.vue'))
const { t, locale } = useI18n()
const route = useRoute()
const auth = useOwnerAuth()
const { notify } = useNotifications()
const { confirm } = useConfirmation()
const id = String(route.params.id)
const current = ref<Submission | null>(null)
const draft = ref<BusinessDraft | null>(null)
const preview = ref<SubmissionVersion | null>(null)
const form = ref<HTMLFormElement | null>(null)
const hours = ref<InstanceType<typeof OpeningHoursEditor> | null>(null)
const uploadInput = ref<HTMLInputElement | null>(null)
const file = ref<File | null>(null)
const showMap = ref(false)
const task = ref<'save' | 'submit' | 'upload' | 'remove' | null>(null)
const busy = computed(() => task.value !== null)
const error = ref<ApiError | null>(null)
const load = useAsync(() => Promise.all([ownerApi.submission(id), ownerApi.options()]))
const options = computed(() => load.data.value?.[1])
const active = computed(() => preview.value?.draft ?? draft.value)
const editable = computed(() => !preview.value && ['draft', 'returned'].includes(current.value?.status ?? ''))
const dirty = computed(
  () =>
    !!current.value &&
    !!draft.value &&
    (JSON.stringify(draft.value) !== JSON.stringify(current.value.draft) ||
      (!!hours.value &&
        JSON.stringify(hours.value.value()) !== JSON.stringify(hoursBody(current.value.draft.hours))) ||
      !!file.value),
)
const canDiscard = useUnsavedChanges(computed(() => editable.value && !busy.value && dirty.value))
const controlsDisabled = computed(() => !editable.value || busy.value)
const point = computed<LatLng | null>(() => {
  const d = active.value
  if (
    !d ||
    d.latitude === null ||
    d.longitude === null ||
    Math.abs(d.latitude) > 90 ||
    Math.abs(d.longitude) > 180
  )
    return null
  return { latitude: d.latitude, longitude: d.longitude }
})
const missing = computed(() =>
  error.value?.code === 'incomplete_business_submission' && Array.isArray(error.value.details)
    ? error.value.details.filter((field): field is string => typeof field === 'string')
    : [],
)
const specs = [
  { key: 'short_description', label: 'shortDescription', max: 300, rows: 2 },
  { key: 'description', label: 'description', max: 10000, rows: 5 },
  { key: 'accessibility', label: 'accessibilityNotes', max: 1000, rows: 2 },
  { key: 'services', label: 'services', max: 2000, rows: 2 },
  { key: 'price_notes', label: 'priceNotes', max: 500, rows: 2 },
] as const

function copy<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T
}

function apply(result: Submission) {
  current.value = result
  draft.value = copy(result.draft)
}

watch(load.data, (data) => {
  if (data) apply(data[0])
})

function setPoint(value: LatLng) {
  if (draft.value && editable.value) {
    draft.value.latitude = value.latitude
    draft.value.longitude = value.longitude
  }
}

function setCoordinate(key: 'latitude' | 'longitude', event: Event) {
  if (!draft.value) return
  const value = (event.target as HTMLInputElement).valueAsNumber
  draft.value[key] = Number.isNaN(value) ? null : value
}

async function saveDraft() {
  if (!current.value || !draft.value) return null
  const data = copy(draft.value)
  data.hours = hours.value?.value() ?? data.hours
  data.public_email = data.public_email?.trim() || null
  const result = await ownerApi.save(id, current.value.revision, data)
  apply(result)
  return result
}

async function action(kind: NonNullable<typeof task.value>, run: () => Promise<void>) {
  if (busy.value) return
  error.value = null
  task.value = kind
  try {
    await run()
  } catch (cause) {
    error.value = toApiError(cause)
  } finally {
    task.value = null
  }
}

function save() {
  return action('save', async () => {
    if (await saveDraft()) notify('success', t('owner.saved'))
  })
}

function submit() {
  if (!form.value?.reportValidity()) return
  return action('submit', async () => {
    await auth.ensure(true)
    if (!auth.user?.email_verified_at) throw new ApiError('owner_email_unverified', '', 403)
    const saved = await saveDraft()
    if (!saved) return
    apply(await ownerApi.submit(id, saved.revision))
    notify('success', t('owner.submitted'))
    showMap.value = false
  })
}

function chooseFile(event: Event) {
  file.value = (event.target as HTMLInputElement).files?.item(0) ?? null
}

function upload() {
  const selected = file.value
  if (!selected || !options.value) return
  if (selected.size > options.value.max_image_bytes) {
    error.value = new ApiError('file_too_large', '', 422)
    return
  }
  if (!form.value?.reportValidity()) return
  return action('upload', async () => {
    const saved = await saveDraft()
    if (!saved) return
    apply(await ownerApi.upload(id, saved.revision, selected))
    file.value = null
    if (uploadInput.value) uploadInput.value.value = ''
    notify('success', t('owner.photoAdded'))
  })
}

async function remove(photoId: string) {
  if (
    busy.value ||
    !form.value?.reportValidity() ||
    !(await confirm({
      title: t('ux.removePhotoTitle'),
      message: t('ux.removePhotoBody'),
      confirmLabel: t('ux.confirmRemove'),
    }))
  )
    return
  return action('remove', async () => {
    const saved = await saveDraft()
    if (!saved) return
    apply(await ownerApi.unlink(id, saved.revision, photoId))
    notify('success', t('owner.photoRemoved'))
  })
}

function showVersion(version: SubmissionVersion | null) {
  if (!preview.value && draft.value && hours.value) draft.value.hours = hours.value.value()
  preview.value = version ? copy(version) : null
  showMap.value = false
}

async function reloadDraft() {
  if (await canDiscard()) await load.run()
}

const panel = 'grid gap-4 rounded-xl border border-stone bg-white p-5 sm:p-7'
const input =
  'min-h-11 w-full rounded-md border border-stone-dark bg-white px-3 py-2 text-walnut disabled:bg-limestone'
const field = 'flex min-w-0 flex-col gap-1'
</script>

<template>
  <section>
    <LoadingState v-if="load.loading.value" />
    <ErrorState v-else-if="load.error.value" :error="load.error.value" retryable @retry="load.run" />
    <template v-else-if="current && active && options">
      <RouterLink
        :to="{ name: 'owner-listing', params: { id: current.business_id } }"
        class="text-sm text-erenik underline underline-offset-4"
      >
        {{ t('owner.backToListing') }}
      </RouterLink>
      <header class="mt-3 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 class="break-words text-3xl sm:text-4xl">{{ active.name || t('owner.untitled') }}</h1>
          <p class="mt-2 text-walnut-soft">
            {{
              preview
                ? t('ux.previousSubmission', { date: formatDateTime(preview.created_at, locale) })
                : t('owner.status.' + current.status)
            }}
          </p>
        </div>
        <div v-if="current.history.length" class="flex flex-wrap items-center gap-3">
          <label :class="field">
            <span class="text-sm font-medium">{{ t('owner.submissionHistory') }}</span>
            <select
              :value="preview?.id ?? ''"
              :class="input"
              :disabled="busy"
              @change="
                showVersion(
                  current.history.find((item) => item.id === ($event.target as HTMLSelectElement).value) ??
                    null,
                )
              "
            >
              <option value="">{{ t('owner.currentVersion') }}</option>
              <option v-for="version in current.history" :key="version.id" :value="version.id">
                {{ t('ux.previousSubmission', { date: formatDateTime(version.created_at, locale) }) }}
              </option>
            </select>
          </label>
        </div>
      </header>
      <div v-if="current.owner_feedback" class="mt-5 rounded-lg border border-stone bg-white p-4">
        <h2 class="text-lg">{{ t('owner.feedback') }}</h2>
        <p class="mt-1 whitespace-pre-line break-words">{{ current.owner_feedback }}</p>
      </div>

      <div v-if="error" class="mt-5">
        <ErrorState
          :error="error"
          :retryable="error.code === 'stale_business_revision'"
          @retry="reloadDraft"
        />
        <ul v-if="missing.length" class="mt-2 list-disc ps-6 text-sm">
          <li v-for="item in missing" :key="item">{{ t('owner.fields.' + item) }}</li>
        </ul>
      </div>
      <form ref="form" class="mt-6" @submit.prevent="save">
        <fieldset :disabled="controlsDisabled" class="grid min-w-0 gap-4">
          <div :class="panel">
            <h2 class="text-xl">{{ t('owner.general') }}</h2>
            <div class="grid gap-4 sm:grid-cols-2">
              <label :class="field"
                >{{ t('owner.fields.name') }}<input v-model="active.name" maxlength="200" :class="input"
              /></label>
              <label :class="field"
                >{{ t('owner.fields.category') }}
                <select v-model="active.category_id" :aria-label="t('owner.fields.category')" :class="input">
                  <option :value="null">{{ t('owner.chooseCategory') }}</option>
                  <option v-for="category in options.categories" :key="category.id" :value="category.id">
                    {{ locale === 'en' ? category.name_en : category.name_sq }}
                  </option>
                </select>
              </label>
            </div>
            <label :class="field"
              >{{ t('owner.fields.address') }}<input v-model="active.address" maxlength="300" :class="input"
            /></label>
            <details v-if="editable">
              <summary class="cursor-pointer text-sm text-erenik">{{ t('ux.advancedLocation') }}</summary>
              <div class="mt-2 grid gap-4 sm:grid-cols-2">
                <label :class="field"
                  >{{ t('owner.fields.latitude') }}
                  <input
                    :value="active.latitude ?? ''"
                    type="number"
                    step="any"
                    min="-90"
                    max="90"
                    :class="input"
                    @input="setCoordinate('latitude', $event)"
                  />
                </label>
                <label :class="field"
                  >{{ t('owner.fields.longitude') }}
                  <input
                    :value="active.longitude ?? ''"
                    type="number"
                    step="any"
                    min="-180"
                    max="180"
                    :class="input"
                    @input="setCoordinate('longitude', $event)"
                  />
                </label>
              </div>
            </details>
            <p v-if="point" class="text-sm text-erenik">{{ t('ux.locationSelected') }}</p>
            <div v-if="editable">
              <AppButton variant="secondary" :aria-expanded="showMap" @click="showMap = !showMap">
                <MapPin class="size-4" aria-hidden="true" />{{
                  t(showMap ? 'owner.hideMap' : 'owner.openMap')
                }}
              </AppButton>
              <template v-if="showMap">
                <p class="mt-3 text-sm text-walnut-soft">{{ t('owner.mapHelp') }}</p>
                <div class="relative isolate mt-2 h-72 overflow-hidden rounded-lg border border-stone">
                  <LeafletMap
                    :markers="[]"
                    :selected="null"
                    :user="null"
                    :label="t('owner.fields.location')"
                    :you-are-here="''"
                    picker
                    :point="point"
                    :picker-label="t('owner.fields.location')"
                    @point="setPoint"
                  />
                </div>
              </template>
            </div>
            <div class="grid gap-4 sm:grid-cols-2">
              <label :class="field"
                >{{ t('owner.fields.phone')
                }}<input v-model="active.phone" type="tel" maxlength="40" :class="input"
              /></label>
              <label :class="field"
                >{{ t('owner.fields.publicEmail')
                }}<input v-model="active.public_email" type="email" maxlength="254" :class="input"
              /></label>
              <label :class="field"
                >{{ t('owner.fields.website')
                }}<input v-model="active.website" type="url" maxlength="500" :class="input"
              /></label>
              <label :class="field"
                >{{ t('owner.fields.access') }}
                <select v-model="active.wheelchair_access" :class="input">
                  <option v-for="key in ['unknown', 'yes', 'limited', 'no']" :key="key" :value="key">
                    {{ t('owner.access.' + key) }}
                  </option>
                </select>
              </label>
            </div>
          </div>

          <div class="grid gap-4 lg:grid-cols-2">
            <div v-for="language in ['sq', 'en'] as const" :key="language" :class="panel">
              <h2 class="text-xl">{{ t('owner.fields.' + language) }}</h2>
              <label v-for="spec in specs" :key="spec.key" :class="field">
                {{ t('owner.fields.' + spec.label) }}
                <textarea
                  v-model="active[language][spec.key]"
                  :lang="language"
                  :rows="spec.rows"
                  :maxlength="spec.max"
                  :class="input"
                />
              </label>
            </div>
          </div>

          <div :class="panel">
            <div>
              <h2 class="text-xl">{{ t('owner.fields.hours') }}</h2>
              <p class="mt-1 text-sm text-walnut-soft">{{ t('owner.hoursHelp') }}</p>
            </div>
            <OpeningHoursEditor ref="hours" :hours="active.hours" :disabled="controlsDisabled" embedded />
          </div>

          <div :class="panel">
            <div>
              <h2 class="text-xl">{{ t('owner.fields.photos') }}</h2>
              <p class="mt-1 text-sm text-walnut-soft">
                {{
                  t('owner.photosHelp', { count: options.max_photos, mb: options.max_image_bytes / 1048576 })
                }}
              </p>
            </div>
            <ul v-if="active.photos.length" class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <li
                v-for="photo in active.photos"
                :key="photo.id"
                class="grid gap-2 rounded-lg border border-stone p-3"
              >
                <img
                  :src="ownerApi.image(id, photo.id)"
                  :alt="active.name || t('owner.fields.photos')"
                  class="aspect-video w-full rounded-md object-cover"
                  loading="lazy"
                />
                <label :class="field"
                  >{{ t('owner.fields.credit') }}<input v-model="photo.credit" maxlength="200" :class="input"
                /></label>
                <label class="flex min-h-10 items-center gap-2">
                  <input
                    v-model="active.primary_photo_id"
                    type="radio"
                    :value="photo.id"
                    name="primary-photo"
                  />{{ t('owner.fields.mainPhoto') }}
                </label>
                <label class="flex min-h-10 items-center gap-2">
                  <input v-model="photo.rights_confirmed" type="checkbox" />{{ t('owner.fields.rights') }}
                </label>
                <AppButton
                  v-if="editable"
                  variant="quiet"
                  class="justify-self-start"
                  @click="remove(photo.id)"
                  >{{ t('owner.removePhoto') }}</AppButton
                >
              </li>
            </ul>
            <div
              v-if="editable && active.photos.length < options.max_photos"
              class="flex flex-wrap items-end gap-3"
            >
              <label :class="field"
                >{{ t('owner.selectPhoto') }}
                <input
                  ref="uploadInput"
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  :class="input"
                  @change="chooseFile"
                />
              </label>
              <AppButton variant="secondary" :disabled="!file" :loading="task === 'upload'" @click="upload"
                ><Upload class="size-4" aria-hidden="true" />{{ t('owner.upload') }}</AppButton
              >
            </div>
          </div>

          <div :class="panel">
            <h2 class="text-xl">{{ t('owner.ownerInformation') }}</h2>
            <p class="text-sm text-walnut-soft">{{ t('owner.privateInfo') }}</p>
            <label :class="field"
              >{{ t('owner.fields.registrationId') }} ·
              {{ t(options.registration_number_required ? 'owner.required' : 'owner.optional') }}
              <input v-model="active.registration_identifier" maxlength="150" :class="input" />
            </label>
            <label class="flex min-h-10 items-center gap-2">
              <input v-model="active.owner_declaration" type="checkbox" />{{ t('owner.declarationText') }}
            </label>
          </div>
        </fieldset>
        <div v-if="editable" class="mt-4 flex flex-wrap items-center gap-3">
          <AppButton variant="secondary" type="submit" :disabled="busy" :loading="task === 'save'">{{
            t('owner.saveDraft')
          }}</AppButton>
          <AppButton :disabled="busy" :loading="task === 'submit'" @click="submit">{{
            t(current.status === 'returned' ? 'owner.resubmit' : 'owner.submit')
          }}</AppButton>
        </div>
      </form>
    </template>
  </section>
</template>
