<script setup lang="ts">
/**
 * QR codes for staff with qr.manage: create, point to a place, switch off, record installation, download print files.
 * The address inside a printed code never changes; only where it leads does.
 */
import { Copy, Download, ExternalLink, Plus, TriangleAlert } from 'lucide-vue-next'
import { computed, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import StatusBadge from '@/components/admin/StatusBadge.vue'
import AppButton from '@/components/ui/AppButton.vue'
import DemoBadge from '@/components/ui/DemoBadge.vue'
import ErrorState from '@/components/ui/ErrorState.vue'
import LoadingState from '@/components/ui/LoadingState.vue'
import { useAsync } from '@/composables/useAsync'
import { useConfirmation } from '@/composables/useConfirmation'
import { useNotifications } from '@/composables/useNotifications'
import { toApiError, type ApiError } from '@/services/http'
import { qrApi, type QRCodeOut, type QRUpdate } from '@/services/qrApi'
import { formatDateTime } from '@/utils/format'

const { t, locale } = useI18n()
const { notify } = useNotifications()
const { confirm } = useConfirmation()
const codes = useAsync(() => qrApi.list())
const places = useAsync(() => qrApi.placeOptions())
const error = ref<ApiError | null>(null)
const busy = ref<string | null>(null)
const draft = reactive({ placeId: '', label: '' })

const items = computed(() => codes.data.value?.items ?? [])

async function act(key: string, work: () => Promise<QRCodeOut>, done: string) {
  if (busy.value) return false
  busy.value = key
  error.value = null
  try {
    const updated = await work()
    const list = codes.data.value
    if (list) {
      const index = list.items.findIndex((i) => i.id === updated.id)
      const nextItems =
        index >= 0 ? list.items.map((i) => (i.id === updated.id ? updated : i)) : [updated, ...list.items]
      codes.data.value = { ...list, items: nextItems }
    }
    notify('success', done)
    return true
  } catch (caught) {
    error.value = toApiError(caught)
    return false
  } finally {
    busy.value = null
  }
}

function create() {
  void act(
    'create',
    () => qrApi.create(draft.placeId || null, draft.label.trim() || null),
    t('qr.admin.created'),
  ).then((saved) => {
    if (saved) Object.assign(draft, { placeId: '', label: '' })
  })
}

async function update(item: QRCodeOut, changes: QRUpdate) {
  if (busy.value) return
  if (
    changes.is_active === false &&
    !(await confirm({
      title: t('qr.admin.deactivate'),
      message: t('ux.qrDeactivateBody'),
      confirmLabel: t('qr.admin.deactivate'),
    }))
  )
    return
  void act(item.id, () => qrApi.update(item.id, changes), t('qr.admin.saved'))
}

function installedDate(item: QRCodeOut): string {
  return item.installed_at ? item.installed_at.slice(0, 10) : ''
}

async function copy(url: string) {
  try {
    await navigator.clipboard.writeText(url)
    notify('success', t('qr.admin.copied'))
  } catch {
    notify('info', t('ux.copyManually'))
  }
}

const TARGET_STYLES: Record<QRCodeOut['target_state'], string> = {
  live: 'text-erenik',
  inactive: 'text-walnut-soft',
  no_place: 'text-danger',
  place_not_public: 'text-danger',
}
const input = 'min-h-11 w-full rounded-md border border-stone-dark bg-white px-3'
</script>

<template>
  <div class="max-w-5xl">
    <h1 class="text-3xl">{{ t('qr.admin.title') }}</h1>
    <p class="mt-2 max-w-3xl text-walnut-soft">{{ t('qr.admin.intro') }}</p>

    <div
      v-if="codes.data.value && !codes.data.value.printable"
      role="note"
      class="mt-6 flex gap-3 border-l-4 border-danger bg-danger-light px-4 py-3"
    >
      <TriangleAlert class="mt-0.5 size-5 shrink-0 text-danger" aria-hidden="true" />
      <p>{{ t('qr.admin.notPrintable', { url: codes.data.value.base_url }) }}</p>
    </div>
    <p class="mt-4 border-l-4 border-ochre bg-ochre-light px-4 py-3">{{ t('qr.admin.installApproval') }}</p>

    <form
      class="mt-8 grid gap-4 rounded-lg bg-white p-4 ring-1 ring-stone sm:grid-cols-[1fr_1fr_auto] sm:items-end"
      @submit.prevent="create"
    >
      <label class="block font-medium">
        {{ t('qr.admin.pointsTo') }}
        <select v-model="draft.placeId" :class="input">
          <option value="">{{ t('qr.admin.noPlaceYet') }}</option>
          <option v-for="p in places.data.value ?? []" :key="p.id" :value="p.id">
            {{ p.name }} ({{ t(`admin.status.${p.status}`) }})
          </option>
        </select>
      </label>
      <label class="block font-medium">
        {{ t('qr.admin.label') }}
        <input
          v-model="draft.label"
          maxlength="200"
          :placeholder="t('qr.admin.labelPlaceholder')"
          :class="input"
        />
      </label>
      <AppButton type="submit" :loading="busy === 'create'">
        <Plus class="size-4" aria-hidden="true" />
        {{ t('qr.admin.create') }}
      </AppButton>
    </form>

    <ErrorState v-if="error" :error="error" />

    <LoadingState v-if="codes.loading.value && !codes.data.value" />
    <ErrorState v-else-if="codes.error.value" :error="codes.error.value" retryable @retry="codes.run" />
    <p v-else-if="!items.length" class="mt-6 text-walnut-soft">{{ t('qr.admin.empty') }}</p>

    <ul v-else class="mt-4 space-y-6">
      <li
        v-for="item in items"
        :key="item.id"
        class="grid gap-5 rounded-lg bg-white p-4 ring-1 ring-stone sm:grid-cols-[10rem_minmax(0,1fr)]"
      >
        <div>
          <img
            :src="qrApi.imageUrl(item.id, 'svg')"
            :alt="t('qr.admin.imageAlt', { code: item.code })"
            width="160"
            height="160"
            class="size-40 rounded-md ring-1 ring-stone"
            :class="!item.is_active ? 'opacity-40' : ''"
          />
          <div class="mt-2 flex flex-wrap gap-2 text-sm">
            <a
              :href="qrApi.imageUrl(item.id, 'svg', true)"
              class="inline-flex min-h-11 items-center gap-1 text-erenik underline"
            >
              <Download class="size-4" aria-hidden="true" /> SVG
            </a>
            <a
              :href="qrApi.imageUrl(item.id, 'png', true)"
              class="inline-flex min-h-11 items-center gap-1 text-erenik underline"
            >
              <Download class="size-4" aria-hidden="true" /> PNG
            </a>
          </div>
        </div>

        <div class="min-w-0 space-y-4">
          <div class="flex flex-wrap items-center gap-2">
            <h2 class="font-mono text-xl tracking-wider">{{ item.code }}</h2>
            <DemoBadge v-if="item.is_demo" />
            <span v-if="item.label" class="text-walnut-soft">{{ item.label }}</span>
          </div>
          <p class="flex flex-wrap items-center gap-2 text-sm">
            <span class="break-all">{{ item.url }}</span>
            <button
              type="button"
              class="inline-flex min-h-11 items-center gap-1 text-erenik"
              @click="copy(item.url)"
            >
              <Copy class="size-4" aria-hidden="true" /> {{ t('qr.admin.copy') }}
            </button>
            <a
              :href="`/q/${item.code}`"
              target="_blank"
              rel="noopener"
              class="inline-flex min-h-11 items-center gap-1 text-erenik"
            >
              <ExternalLink class="size-4" aria-hidden="true" /> {{ t('qr.admin.test') }}
            </a>
          </p>
          <p class="font-medium" :class="TARGET_STYLES[item.target_state]">
            {{ t(`qr.admin.target.${item.target_state}`) }}
            <template v-if="item.place">
              : {{ item.place.name }} <StatusBadge :status="item.place.status" class="ml-1 align-middle" />
            </template>
          </p>

          <div class="grid gap-4 sm:grid-cols-2">
            <label class="block text-sm font-medium">
              {{ t('qr.admin.pointsTo') }}
              <select
                :value="item.place?.id ?? ''"
                :class="input"
                :disabled="busy !== null"
                @change="update(item, { place_id: ($event.target as HTMLSelectElement).value || null })"
              >
                <option value="">{{ t('qr.admin.noPlaceYet') }}</option>
                <option v-for="p in places.data.value ?? []" :key="p.id" :value="p.id">{{ p.name }}</option>
              </select>
            </label>
            <label class="block text-sm font-medium">
              {{ t('qr.admin.installedOn') }}
              <input
                type="date"
                :value="installedDate(item)"
                :class="input"
                :disabled="busy !== null"
                @change="
                  update(item, {
                    installed_at: ($event.target as HTMLInputElement).value
                      ? `${($event.target as HTMLInputElement).value}T12:00:00Z`
                      : null,
                  })
                "
              />
            </label>
          </div>

          <div class="flex flex-wrap items-center gap-x-6 gap-y-2 text-sm text-walnut-soft">
            <span>{{ t('qr.admin.scans', { n: item.scan_count }, item.scan_count) }}</span>
            <span v-if="item.last_scanned_at">
              {{ t('qr.admin.lastScan', { date: formatDateTime(item.last_scanned_at, locale) }) }}
            </span>
            <AppButton
              class="ml-auto"
              :variant="item.is_active ? 'secondary' : 'primary'"
              :loading="busy === item.id"
              @click="update(item, { is_active: !item.is_active })"
            >
              {{ item.is_active ? t('qr.admin.deactivate') : t('qr.admin.activate') }}
            </AppButton>
          </div>
        </div>
      </li>
    </ul>
  </div>
</template>
