<script setup lang="ts">
/**
 * Status, history, the approver's note, the publish checklist and the workflow buttons the server allows.
 * Reject and unpublish ask for a message; archive and unpublish ask for confirmation.
 */
import { CircleAlert, CircleCheck, TriangleAlert } from 'lucide-vue-next'
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import AppButton from '@/components/ui/AppButton.vue'
import { useConfirmation } from '@/composables/useConfirmation'
import type { Issue, PlaceAdminDetail, WorkflowAction } from '@/types/api'
import { formatDateTime } from '@/utils/format'
import StatusBadge from './StatusBadge.vue'

const props = defineProps<{ place: PlaceAdminDetail; busy?: WorkflowAction | null }>()
const emit = defineEmits<{ action: [action: WorkflowAction, note?: string] }>()
const { t, locale } = useI18n()
const { confirm } = useConfirmation()

const blocking = computed(() => props.place.issues.filter((i) => i.severity === 'blocking'))
const warnings = computed(() => props.place.issues.filter((i) => i.severity === 'warning'))
const noteFor = ref<WorkflowAction | null>(null)
const note = ref('')

function issueText(issue: Issue): string {
  const language = issue.locale ? t(`admin.localeNames.${issue.locale}`) : ''
  return t(`admin.issues.${issue.code}`, { locale: language })
}

async function start(action: WorkflowAction) {
  if (action === 'reject' || action === 'unpublish') {
    noteFor.value = action
    note.value = ''
    return
  }
  if (
    action === 'archive' &&
    !(await confirm({
      title: t('ux.confirmPublicationTitle'),
      message: t('admin.editor.actions.confirmArchive'),
      confirmLabel: t('admin.editor.actions.archive'),
    }))
  )
    return
  emit('action', action)
}

async function confirmNote() {
  if (
    noteFor.value === 'unpublish' &&
    !(await confirm({
      title: t('ux.confirmPublicationTitle'),
      message: t('admin.editor.actions.confirmUnpublish'),
      confirmLabel: t('admin.editor.actions.unpublish'),
    }))
  )
    return
  emit('action', noteFor.value!, note.value.trim() || undefined)
  noteFor.value = null
}

const PRIMARY: WorkflowAction[] = ['submit', 'approve', 'restore']
</script>

<template>
  <section aria-labelledby="workflow-title" class="space-y-5">
    <div class="flex flex-wrap items-center gap-3">
      <h2 id="workflow-title" class="text-xl">{{ t('admin.editor.sections.workflow') }}</h2>
      <StatusBadge :status="place.status" />
    </div>

    <ul class="space-y-1 text-sm text-walnut-soft">
      <li v-if="place.submitted_by && place.submitted_at">
        {{
          t('admin.editor.history.submitted', {
            name: place.submitted_by.full_name,
            date: formatDateTime(place.submitted_at, locale),
          })
        }}
      </li>
      <li v-if="place.approved_by && place.approved_at">
        {{
          t('admin.editor.history.approved', {
            name: place.approved_by.full_name,
            date: formatDateTime(place.approved_at, locale),
          })
        }}
      </li>
    </ul>

    <div v-if="place.review_note" class="border-l-4 border-ochre bg-ochre-light px-4 py-3">
      <p class="font-medium">{{ t('admin.editor.reviewNote') }}</p>
      <p class="mt-1 whitespace-pre-line">{{ place.review_note }}</p>
    </div>

    <div>
      <h3 class="font-sans text-base font-bold">{{ t('admin.editor.checklist') }}</h3>
      <p v-if="!blocking.length" class="mt-2 flex items-center gap-2 text-erenik">
        <CircleCheck class="size-5" aria-hidden="true" /> {{ t('admin.editor.checklistDone') }}
      </p>
      <ul v-else class="mt-2 space-y-1">
        <li v-for="issue in blocking" :key="issue.code + issue.locale" class="flex gap-2">
          <CircleAlert class="mt-0.5 size-5 shrink-0 text-danger" aria-hidden="true" />
          {{ issueText(issue) }}
        </li>
      </ul>
      <template v-if="warnings.length">
        <h3 class="mt-4 font-sans text-base font-bold">{{ t('admin.editor.warnings') }}</h3>
        <ul class="mt-2 space-y-1">
          <li v-for="issue in warnings" :key="issue.code + issue.locale" class="flex gap-2 text-walnut-soft">
            <TriangleAlert class="mt-0.5 size-5 shrink-0 text-ochre" aria-hidden="true" />
            {{ issueText(issue) }}
          </li>
        </ul>
      </template>
    </div>

    <div v-if="noteFor" class="space-y-3 rounded-lg bg-white p-4 ring-1 ring-stone">
      <label for="workflow-note" class="block font-medium">{{ t('admin.editor.actions.note') }}</label>
      <textarea
        id="workflow-note"
        v-model="note"
        rows="3"
        maxlength="2000"
        :placeholder="t('admin.editor.actions.notePlaceholder')"
        class="w-full rounded-md border border-stone-dark bg-white px-3 py-2"
      />
      <div class="flex gap-2">
        <AppButton
          :disabled="noteFor === 'reject' && !note.trim()"
          :loading="busy === noteFor"
          @click="confirmNote"
        >
          {{ t(`admin.editor.actions.${noteFor}`) }}
        </AppButton>
        <AppButton variant="quiet" @click="noteFor = null">{{ t('admin.editor.actions.cancel') }}</AppButton>
      </div>
    </div>

    <div v-else-if="place.allowed_actions.length" class="flex flex-wrap gap-2">
      <AppButton
        v-for="action in place.allowed_actions"
        :key="action"
        :variant="PRIMARY.includes(action) ? 'primary' : 'secondary'"
        :loading="busy === action"
        :disabled="busy !== null || ((action === 'submit' || action === 'approve') && blocking.length > 0)"
        @click="start(action)"
      >
        {{ t(`admin.editor.actions.${action}`) }}
      </AppButton>
    </div>
  </section>
</template>
