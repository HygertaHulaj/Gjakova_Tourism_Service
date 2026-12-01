<script setup lang="ts">
/** The place's 3D model: upload (with preparation guidance), descriptions in both languages, rights, removal. */
import { Box, ExternalLink, EyeOff, Trash2, Upload } from 'lucide-vue-next'
import { computed, defineAsyncComponent, reactive, ref, useId, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { formatBytes } from '@/components/place/modelViewer'
import AppButton from '@/components/ui/AppButton.vue'
import DemoBadge from '@/components/ui/DemoBadge.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import { useConfirmation } from '@/composables/useConfirmation'
import { useNotifications } from '@/composables/useNotifications'
import { adminPlacesApi } from '@/services/adminPlacesApi'
import { toApiError, type ApiError } from '@/services/http'
import type { MediaAdmin, PlaceAdminDetail } from '@/types/api'

const props = defineProps<{ placeId: string; model: MediaAdmin | null; editable: boolean }>()
const emit = defineEmits<{ updated: [detail: PlaceAdminDetail] }>()
const { t, locale } = useI18n()
const { confirm } = useConfirmation()
const { notify } = useNotifications()
const id = useId()

const busy = ref(false)
const error = ref<ApiError | null>(null)
const fileInput = ref<HTMLInputElement | null>(null)
const Model3DViewer = defineAsyncComponent(() => import('@/components/place/Model3DViewer.vue'))
const previewOpen = ref(false)
const preview = computed(() => {
  const model = props.model
  if (!model?.urls.model) return null
  const language = locale.value === 'sq' ? 'sq' : 'en'
  return {
    url:
      import.meta.env.VITE_CONCEPT_PREVIEW === 'true'
        ? model.urls.model.replace(/^\/media\//, '/api/concept-media/')
        : model.urls.model,
    size_bytes: model.size_bytes,
    alt: model.alt_text[language] ?? '',
    caption: model.caption[language] ?? null,
    credit: model.credit,
    is_placeholder: model.is_demo,
  }
})
watch(
  () => props.model?.id,
  () => (previewOpen.value = false),
)
const empty = () => ({
  altSq: '',
  altEn: '',
  captionSq: '',
  captionEn: '',
  credit: '',
  license: '',
  rights: false,
})
const form = reactive({ file: null as File | null, ...empty() })
const edit = reactive(empty())

watch(
  () => props.model,
  (m) =>
    Object.assign(edit, {
      altSq: m?.alt_text.sq ?? '',
      altEn: m?.alt_text.en ?? '',
      captionSq: m?.caption.sq ?? '',
      captionEn: m?.caption.en ?? '',
      credit: m?.credit ?? '',
      license: m?.license ?? '',
      rights: m?.rights_confirmed ?? false,
    }),
  { immediate: true },
)

async function run(work: () => Promise<PlaceAdminDetail>): Promise<boolean> {
  if (busy.value) return false
  busy.value = true
  error.value = null
  try {
    emit('updated', await work())
    notify('success', t('admin.editor.saved'))
    return true
  } catch (caught) {
    error.value = toApiError(caught)
    return false
  } finally {
    busy.value = false
  }
}

async function upload() {
  if (!form.file) return
  const ok = await run(() =>
    adminPlacesApi.uploadModel(props.placeId, {
      file: form.file!,
      rightsConfirmed: form.rights,
      alt: { sq: form.altSq, en: form.altEn },
      caption: { sq: form.captionSq, en: form.captionEn },
      credit: form.credit,
      license: form.license,
    }),
  )
  if (ok) {
    Object.assign(form, { file: null, ...empty() })
    if (fileInput.value) fileInput.value.value = ''
  }
}

function save() {
  void run(() =>
    adminPlacesApi.updateMedia(props.model!.id, {
      alt_text: { sq: edit.altSq, en: edit.altEn },
      caption: { sq: edit.captionSq, en: edit.captionEn },
      credit: edit.credit || null,
      license: edit.license || null,
      rights_confirmed: edit.rights,
    }),
  )
}

async function remove() {
  const model = props.model
  if (
    model &&
    !busy.value &&
    (await confirm({
      title: t('ux.removeModelTitle'),
      message: t('admin.editor.model.confirmRemove'),
      confirmLabel: t('ux.removeModel'),
    }))
  )
    await run(() => adminPlacesApi.deleteMedia(model.id))
}

const input = 'min-h-11 w-full rounded-md border border-stone-dark bg-white px-3 disabled:bg-limestone-deep'
</script>

<template>
  <div class="space-y-4">
    <ErrorState v-if="error" :error="error" />

    <form v-if="model" class="space-y-4 rounded-lg bg-white p-4 ring-1 ring-stone" @submit.prevent="save">
      <div class="flex flex-wrap items-center gap-3">
        <Box class="size-6 text-erenik" aria-hidden="true" />
        <span class="min-w-0 font-medium wrap-anywhere">{{ model.original_filename ?? 'model.glb' }}</span>
        <span class="text-walnut-soft">{{ formatBytes(model.size_bytes, locale) }}</span>
        <DemoBadge v-if="model.is_demo" />
        <span v-if="!model.rights_confirmed" class="inline-flex items-center gap-1 text-sm">
          <EyeOff class="size-4" aria-hidden="true" /> {{ t('admin.editor.model.hidden') }}
        </span>
        <a
          :href="preview?.url"
          target="_blank"
          rel="noopener"
          class="ml-auto inline-flex min-h-11 items-center gap-1 text-erenik underline"
        >
          <ExternalLink class="size-4" aria-hidden="true" /> {{ t('admin.editor.model.download') }}
        </a>
      </div>
      <AppButton
        v-if="preview"
        variant="secondary"
        :aria-expanded="previewOpen"
        @click="previewOpen = !previewOpen"
      >
        {{ t(previewOpen ? 'admin.editor.model.closePreview' : 'admin.editor.model.preview') }}
      </AppButton>
      <Model3DViewer
        v-if="preview && previewOpen"
        :model="preview"
        :poster="null"
        :place-name="model.original_filename ?? 'model.glb'"
      />
      <fieldset :disabled="!editable || busy" class="grid gap-3 sm:grid-cols-2">
        <label class="flex items-start gap-2 sm:col-span-2">
          <input v-model="edit.rights" type="checkbox" class="mt-1 size-5 accent-erenik" />
          <span>{{ t('admin.editor.model.rights') }}</span>
        </label>
        <label class="block text-sm font-medium"
          >{{ t('admin.editor.model.altSq')
          }}<input v-model="edit.altSq" lang="sq" maxlength="300" :class="input"
        /></label>
        <label class="block text-sm font-medium"
          >{{ t('admin.editor.model.altEn')
          }}<input v-model="edit.altEn" lang="en" maxlength="300" :class="input"
        /></label>
        <label class="block text-sm font-medium"
          >{{ t('admin.editor.model.captionSq')
          }}<input v-model="edit.captionSq" lang="sq" maxlength="300" :class="input"
        /></label>
        <label class="block text-sm font-medium"
          >{{ t('admin.editor.model.captionEn')
          }}<input v-model="edit.captionEn" lang="en" maxlength="300" :class="input"
        /></label>
        <label class="block text-sm font-medium"
          >{{ t('admin.editor.photos.credit') }}<input v-model="edit.credit" maxlength="200" :class="input"
        /></label>
        <label class="block text-sm font-medium"
          >{{ t('admin.editor.photos.license') }}<input v-model="edit.license" maxlength="100" :class="input"
        /></label>
        <div class="flex flex-wrap gap-2 sm:col-span-2">
          <AppButton type="submit" variant="secondary" :loading="busy">{{
            t('admin.editor.model.save')
          }}</AppButton>
          <button
            type="button"
            class="ml-auto flex min-h-11 items-center gap-1 rounded-md px-3 text-danger hover:bg-danger-light"
            @click="remove"
          >
            <Trash2 class="size-4" aria-hidden="true" /> {{ t('admin.editor.model.remove') }}
          </button>
        </div>
      </fieldset>
    </form>

    <form
      v-else-if="editable"
      class="space-y-3 rounded-lg border border-dashed border-stone-dark p-4"
      @submit.prevent="upload"
    >
      <p class="text-sm text-walnut-soft">{{ t('admin.editor.model.guidance') }}</p>
      <fieldset :disabled="busy" class="space-y-3">
        <label :for="`${id}-file`" class="block text-sm font-medium">{{
          t('admin.editor.model.file')
        }}</label>
        <input
          :id="`${id}-file`"
          ref="fileInput"
          type="file"
          accept=".glb,model/gltf-binary"
          required
          class="block w-full text-sm file:mr-3 file:min-h-11 file:rounded-md file:border-0 file:bg-erenik-light file:px-4 file:text-erenik"
          @change="form.file = ($event.target as HTMLInputElement).files?.[0] ?? null"
        />
        <label class="flex items-start gap-2">
          <input v-model="form.rights" type="checkbox" class="mt-1 size-5 accent-erenik" />
          <span>{{ t('admin.editor.model.rights') }}</span>
        </label>
        <div class="grid gap-3 sm:grid-cols-2">
          <label class="block text-sm font-medium"
            >{{ t('admin.editor.model.altSq')
            }}<input v-model="form.altSq" lang="sq" maxlength="300" :class="input"
          /></label>
          <label class="block text-sm font-medium"
            >{{ t('admin.editor.model.altEn')
            }}<input v-model="form.altEn" lang="en" maxlength="300" :class="input"
          /></label>
          <label class="block text-sm font-medium"
            >{{ t('admin.editor.model.captionSq')
            }}<input v-model="form.captionSq" lang="sq" maxlength="300" :class="input"
          /></label>
          <label class="block text-sm font-medium"
            >{{ t('admin.editor.model.captionEn')
            }}<input v-model="form.captionEn" lang="en" maxlength="300" :class="input"
          /></label>
          <label class="block text-sm font-medium"
            >{{ t('admin.editor.photos.credit') }}<input v-model="form.credit" maxlength="200" :class="input"
          /></label>
          <label class="block text-sm font-medium"
            >{{ t('admin.editor.photos.license')
            }}<input v-model="form.license" maxlength="100" :class="input"
          /></label>
        </div>
        <AppButton type="submit" :loading="busy" :disabled="!form.file">
          <Upload class="size-4" aria-hidden="true" />
          {{ t('admin.editor.model.upload') }}
        </AppButton>
      </fieldset>
    </form>

    <p v-else class="text-walnut-soft">{{ t('admin.editor.model.none') }}</p>
  </div>
</template>
