<script setup lang="ts">
/**
 * Create a place (route admin-place-new) or edit one (admin-place). The server decides what the current user may
 * change (`editable`, `media_editable`, `allowed_actions`); the page only reflects it.
 */
import { ArrowLeft } from 'lucide-vue-next'
import { computed, ref, shallowRef, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute, useRouter } from 'vue-router'
import MediaManager from '@/components/admin/MediaManager.vue'
import ModelManager from '@/components/admin/ModelManager.vue'
import OpeningHoursEditor from '@/components/admin/OpeningHoursEditor.vue'
import PlaceDetailsForm from '@/components/admin/PlaceDetailsForm.vue'
import StatusBadge from '@/components/admin/StatusBadge.vue'
import WorkflowPanel from '@/components/admin/WorkflowPanel.vue'
import AppButton from '@/components/ui/AppButton.vue'
import DemoBadge from '@/components/ui/DemoBadge.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { useAsync } from '@/composables/useAsync'
import { useNotifications } from '@/composables/useNotifications'
import { useUnsavedChanges } from '@/composables/useUnsavedChanges'
import { adminPlacesApi } from '@/services/adminPlacesApi'
import { ApiError, toApiError } from '@/services/http'
import type { OpeningHoursAdmin, PlaceAdminDetail, WorkflowAction } from '@/types/api'
import { detailToForm, emptyForm, formToBody, type PlaceForm } from '@/utils/placeForm'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const { notify } = useNotifications()

const isNew = computed(() => route.name === 'admin-place-new')
const placeId = computed(() => (isNew.value ? null : String(route.params.id)))

const categories = useAsync(() => adminPlacesApi.categories())
const place = shallowRef<PlaceAdminDetail | null>(null)
const form = ref<PlaceForm>(emptyForm())
const loading = ref(false)
const loadError = ref<ApiError | null>(null)
const saving = ref<'details' | 'hours' | null>(null)
const busyAction = ref<WorkflowAction | null>(null)
const error = ref<ApiError | null>(null)
const savedForm = ref(JSON.stringify(form.value))
const canDiscard = useUnsavedChanges(
  computed(() => !loading.value && JSON.stringify(form.value) !== savedForm.value),
)

function apply(detail: PlaceAdminDetail) {
  place.value = detail
  form.value = detailToForm(detail)
  savedForm.value = JSON.stringify(form.value)
}

async function load() {
  if (!placeId.value) {
    place.value = null
    form.value = emptyForm()
    savedForm.value = JSON.stringify(form.value)
    return
  }
  loading.value = true
  loadError.value = null
  try {
    apply(await adminPlacesApi.get(placeId.value))
  } catch (caught) {
    loadError.value = toApiError(caught)
  } finally {
    loading.value = false
  }
}
watch(placeId, () => void load(), { immediate: true })

const title = computed(() => {
  if (isNew.value) return t('admin.editor.newTitle')
  const texts = place.value?.translations
  return texts?.sq?.name || texts?.en?.name || place.value?.slug || ''
})

async function attempt<T>(work: () => Promise<T>, done?: string): Promise<T | null> {
  error.value = null
  try {
    const result = await work()
    if (done) notify('success', done)
    return result
  } catch (caught) {
    error.value = toApiError(caught)
    return null
  }
}

async function saveDetails() {
  if (saving.value || busyAction.value) return
  if (!form.value.latitude.trim() || !form.value.longitude.trim()) {
    error.value = new ApiError('location_required', '', 422)
    return
  }
  saving.value = 'details'
  if (isNew.value) {
    const created = await attempt(
      () => adminPlacesApi.create(formToBody(form.value, { forCreate: true })),
      t('admin.editor.saved'),
    )
    saving.value = null
    if (created) {
      apply(created)
      await router.replace({ name: 'admin-place', params: { id: created.id } })
    }
    return
  }
  const updated = await attempt(
    () => adminPlacesApi.update(placeId.value!, formToBody(form.value)),
    t('admin.editor.saved'),
  )
  if (updated) apply(updated)
  saving.value = null
}

async function saveHours(hours: OpeningHoursAdmin) {
  if (saving.value || busyAction.value) return
  saving.value = 'hours'
  const updated = await attempt(() => adminPlacesApi.setHours(placeId.value!, hours), t('admin.editor.saved'))
  if (updated) place.value = updated
  saving.value = null
}

async function runAction(action: WorkflowAction, note?: string) {
  if (saving.value || busyAction.value || !(await canDiscard())) return
  busyAction.value = action
  const updated = await attempt(
    () => adminPlacesApi.transition(placeId.value!, action, note),
    t(`admin.editor.done.${action}`),
  )
  if (updated) apply(updated)
  busyAction.value = null
}
</script>

<template>
  <div class="max-w-5xl">
    <RouterLink
      :to="{ name: 'admin-places' }"
      class="inline-flex min-h-11 items-center gap-1 text-erenik hover:underline"
    >
      <ArrowLeft class="size-4" aria-hidden="true" />
      {{ t('admin.editor.backToList') }}
    </RouterLink>

    <LoadingState v-if="loading || categories.loading.value" />
    <ErrorState v-else-if="loadError" class="mt-4" :error="loadError" retryable @retry="load" />

    <template v-else>
      <header class="mt-2 flex flex-wrap items-center gap-3">
        <h1 class="text-3xl">{{ title }}</h1>
        <StatusBadge v-if="place" :status="place.status" />
        <DemoBadge v-if="place?.is_demo" />
      </header>

      <ErrorState v-if="error" class="mt-1" :error="error" />

      <p
        v-if="place && !place.editable"
        class="mt-4 border-l-4 border-stone-dark bg-limestone-deep px-4 py-3"
      >
        {{ t('admin.editor.readOnly') }}
      </p>
      <p
        v-else-if="place?.status === 'published'"
        class="mt-4 border-l-4 border-ochre bg-ochre-light px-4 py-3"
      >
        {{ t('admin.editor.publishedEditWarning') }}
      </p>

      <div class="mt-8 grid gap-12 xl:grid-cols-[minmax(0,1fr)_20rem]">
        <div class="min-w-0 space-y-14">
          <form novalidate @submit.prevent="saveDetails">
            <PlaceDetailsForm
              v-model="form"
              :categories="categories.data.value ?? []"
              :slug-locked="place?.slug_locked"
              :disabled="place ? !place.editable : false"
            />
            <AppButton
              v-if="isNew || place?.editable"
              class="mt-8"
              type="submit"
              :loading="saving === 'details'"
            >
              <template v-if="isNew">{{
                saving ? t('admin.editor.creating') : t('admin.editor.create')
              }}</template>
              <template v-else>{{
                saving === 'details' ? t('admin.editor.saving') : t('admin.editor.save')
              }}</template>
            </AppButton>
          </form>

          <section v-if="place" aria-labelledby="hours-title">
            <h2 id="hours-title" class="mb-4 text-xl">{{ t('admin.editor.sections.hours') }}</h2>
            <OpeningHoursEditor
              :hours="place.opening_hours"
              :disabled="!place.editable"
              :saving="saving === 'hours'"
              @save="saveHours"
            />
          </section>

          <section v-if="place" aria-labelledby="photos-title">
            <h2 id="photos-title" class="mb-4 text-xl">{{ t('admin.editor.sections.photos') }}</h2>
            <MediaManager
              :place-id="place.id"
              :media="place.media.filter((m) => m.kind === 'image')"
              :editable="place.media_editable"
              @updated="place = $event"
            />
          </section>

          <section v-if="place" aria-labelledby="model-editor-title">
            <h2 id="model-editor-title" class="mb-4 text-xl">{{ t('admin.editor.sections.model') }}</h2>
            <ModelManager
              :place-id="place.id"
              :model="place.media.find((m) => m.kind === 'model_3d') ?? null"
              :editable="place.media_editable"
              @updated="place = $event"
            />
          </section>
        </div>

        <aside v-if="place" class="xl:sticky xl:top-6 xl:self-start">
          <WorkflowPanel :place="place" :busy="busyAction" @action="runAction" />
        </aside>
      </div>
    </template>
  </div>
</template>
