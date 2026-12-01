<script setup lang="ts">
/** Photos of a place: upload with rights confirmation, per-photo details, cover choice, removal. */
import { EyeOff, Star, Trash2, Upload } from 'lucide-vue-next'
import { reactive, ref, useId, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import AppButton from '@/components/ui/AppButton.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import { useConfirmation } from '@/composables/useConfirmation'
import { useNotifications } from '@/composables/useNotifications'
import { adminPlacesApi } from '@/services/adminPlacesApi'
import { toApiError, type ApiError } from '@/services/http'
import type { MediaAdmin, PlaceAdminDetail } from '@/types/api'

const props = defineProps<{ placeId: string; media: MediaAdmin[]; editable: boolean }>()
const emit = defineEmits<{ updated: [detail: PlaceAdminDetail] }>()
const { t } = useI18n()
const { confirm } = useConfirmation()
const { notify } = useNotifications()
const id = useId()

const busy = ref<string | null>(null)
const error = ref<ApiError | null>(null)
const fileInput = ref<HTMLInputElement | null>(null)
const upload = reactive({
  file: null as File | null,
  rights: false,
  altSq: '',
  altEn: '',
  credit: '',
  license: '',
})

interface PhotoDraft {
  altSq: string
  altEn: string
  credit: string
  license: string
  rights: boolean
}
const drafts = ref<Record<string, PhotoDraft>>({})
watch(
  () => props.media,
  (media) => {
    drafts.value = Object.fromEntries(
      media.map((m) => [
        m.id,
        {
          altSq: m.alt_text.sq ?? '',
          altEn: m.alt_text.en ?? '',
          credit: m.credit ?? '',
          license: m.license ?? '',
          rights: m.rights_confirmed,
        },
      ]),
    )
  },
  { immediate: true },
)

async function run(key: string, call: () => Promise<PlaceAdminDetail>, message = t('admin.editor.saved')) {
  if (busy.value) return false
  busy.value = key
  error.value = null
  try {
    emit('updated', await call())
    notify('success', message)
    return true
  } catch (caught) {
    error.value = toApiError(caught)
    return false
  } finally {
    busy.value = null
  }
}

async function submitUpload() {
  if (!upload.file) return
  const ok = await run(
    'upload',
    () =>
      adminPlacesApi.upload(props.placeId, {
        file: upload.file!,
        rightsConfirmed: upload.rights,
        alt: { sq: upload.altSq, en: upload.altEn },
        credit: upload.credit,
        license: upload.license,
      }),
    t('ux.imageUploaded'),
  )
  if (ok) {
    Object.assign(upload, { file: null, rights: false, altSq: '', altEn: '', credit: '', license: '' })
    if (fileInput.value) fileInput.value.value = ''
  }
}

function savePhoto(media: MediaAdmin) {
  const d = drafts.value[media.id]!
  return run(media.id, () =>
    adminPlacesApi.updateMedia(media.id, {
      alt_text: { sq: d.altSq, en: d.altEn },
      credit: d.credit || null,
      license: d.license || null,
      rights_confirmed: d.rights,
    }),
  )
}

async function remove(media: MediaAdmin) {
  if (
    busy.value ||
    !(await confirm({
      title: t('ux.removePhotoTitle'),
      message: t('admin.editor.photos.confirmRemove'),
      confirmLabel: t('ux.confirmRemove'),
    }))
  )
    return
  await run(media.id, () => adminPlacesApi.deleteMedia(media.id), t('ux.imageRemoved'))
}

const input = 'min-h-11 w-full rounded-md border border-stone-dark bg-white px-3 disabled:bg-limestone-deep'
</script>

<template>
  <div class="space-y-6">
    <ErrorState v-if="error" :error="error" />

    <p v-if="!media.length" class="text-walnut-soft">{{ t('admin.editor.photos.none') }}</p>
    <ul class="grid gap-6 lg:grid-cols-2">
      <li v-for="m in media" :key="m.id" class="rounded-lg bg-white p-4 ring-1 ring-stone">
        <div class="relative">
          <img
            :src="m.urls.md"
            :alt="m.alt_text.sq ?? ''"
            class="aspect-[4/3] w-full rounded-md object-cover"
          />
          <span
            v-if="m.is_primary"
            class="absolute top-2 left-2 inline-flex items-center gap-1 rounded-md bg-erenik px-2 py-0.5 text-sm text-limestone"
          >
            <Star class="size-4" aria-hidden="true" /> {{ t('admin.editor.photos.cover') }}
          </span>
          <span
            v-if="!m.rights_confirmed"
            class="absolute top-2 right-2 inline-flex items-center gap-1 rounded-md bg-ochre-light px-2 py-0.5 text-sm"
          >
            <EyeOff class="size-4" aria-hidden="true" /> {{ t('admin.editor.photos.hidden') }}
          </span>
        </div>
        <form v-if="drafts[m.id]" class="mt-3 space-y-3" @submit.prevent="savePhoto(m)">
          <fieldset :disabled="!editable || busy !== null" class="space-y-3">
            <label class="flex items-start gap-2">
              <input v-model="drafts[m.id]!.rights" type="checkbox" class="mt-1 size-5 accent-erenik" />
              <span>{{ t('admin.editor.photos.rights') }}</span>
            </label>
            <label class="block text-sm font-medium">
              {{ t('admin.editor.photos.altSq') }}
              <input v-model="drafts[m.id]!.altSq" maxlength="300" lang="sq" :class="input" />
            </label>
            <label class="block text-sm font-medium">
              {{ t('admin.editor.photos.altEn') }}
              <input v-model="drafts[m.id]!.altEn" maxlength="300" lang="en" :class="input" />
            </label>
            <div class="grid gap-3 sm:grid-cols-2">
              <label class="block text-sm font-medium">
                {{ t('admin.editor.photos.credit') }}
                <input v-model="drafts[m.id]!.credit" maxlength="200" :class="input" />
              </label>
              <label class="block text-sm font-medium">
                {{ t('admin.editor.photos.license') }}
                <input v-model="drafts[m.id]!.license" maxlength="100" :class="input" />
              </label>
            </div>
            <div class="flex flex-wrap gap-2">
              <AppButton type="submit" variant="secondary" :loading="busy === m.id">{{
                t('admin.editor.photos.savePhoto')
              }}</AppButton>
              <AppButton
                v-if="!m.is_primary"
                variant="quiet"
                @click="run(m.id, () => adminPlacesApi.updateMedia(m.id, { is_primary: true }))"
              >
                <Star class="size-4" aria-hidden="true" /> {{ t('admin.editor.photos.makeCover') }}
              </AppButton>
              <button
                type="button"
                class="ml-auto flex min-h-11 items-center gap-1 rounded-md px-3 text-danger hover:bg-danger-light"
                @click="remove(m)"
              >
                <Trash2 class="size-4" aria-hidden="true" /> {{ t('admin.editor.photos.remove') }}
              </button>
            </div>
          </fieldset>
        </form>
      </li>
    </ul>

    <form
      v-if="editable"
      class="space-y-3 rounded-lg border border-dashed border-stone-dark p-4"
      @submit.prevent="submitUpload"
    >
      <h3 class="font-sans text-base font-bold">{{ t('admin.editor.photos.upload') }}</h3>
      <fieldset :disabled="busy !== null" class="space-y-3">
        <label :for="`${id}-file`" class="block text-sm font-medium">{{
          t('admin.editor.photos.file')
        }}</label>
        <input
          :id="`${id}-file`"
          ref="fileInput"
          type="file"
          accept="image/jpeg,image/png,image/webp"
          required
          class="block w-full text-sm file:mr-3 file:min-h-11 file:rounded-md file:border-0 file:bg-erenik-light file:px-4 file:text-erenik"
          @change="upload.file = ($event.target as HTMLInputElement).files?.[0] ?? null"
        />
        <label class="flex items-start gap-2">
          <input v-model="upload.rights" type="checkbox" class="mt-1 size-5 accent-erenik" />
          <span>
            {{ t('admin.editor.photos.rights') }}
            <span class="block text-sm text-walnut-soft">{{ t('admin.editor.photos.rightsHint') }}</span>
          </span>
        </label>
        <div class="grid gap-3 sm:grid-cols-2">
          <label class="block text-sm font-medium"
            >{{ t('admin.editor.photos.altSq')
            }}<input v-model="upload.altSq" maxlength="300" lang="sq" :class="input"
          /></label>
          <label class="block text-sm font-medium"
            >{{ t('admin.editor.photos.altEn')
            }}<input v-model="upload.altEn" maxlength="300" lang="en" :class="input"
          /></label>
          <label class="block text-sm font-medium"
            >{{ t('admin.editor.photos.credit')
            }}<input v-model="upload.credit" maxlength="200" :class="input"
          /></label>
          <label class="block text-sm font-medium"
            >{{ t('admin.editor.photos.license')
            }}<input v-model="upload.license" maxlength="100" :class="input"
          /></label>
        </div>
        <AppButton type="submit" :loading="busy === 'upload'" :disabled="!upload.file">
          <Upload class="size-4" aria-hidden="true" />
          {{ busy === 'upload' ? t('admin.editor.photos.uploading') : t('admin.editor.photos.upload') }}
        </AppButton>
      </fieldset>
    </form>
  </div>
</template>
