import { onBeforeUnmount, watch, type Ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { onBeforeRouteLeave, onBeforeRouteUpdate } from 'vue-router'
import { useConfirmation } from './useConfirmation'

export function useUnsavedChanges(dirty: Readonly<Ref<boolean>>) {
  const { t } = useI18n()
  const { confirm } = useConfirmation()

  function canDiscard() {
    return (
      !dirty.value ||
      confirm({
        title: t('ux.unsavedTitle'),
        message: t('ux.unsavedBody'),
        confirmLabel: t('ux.discard'),
      })
    )
  }

  function beforeUnload(event: BeforeUnloadEvent) {
    event.preventDefault()
    event.returnValue = ''
  }

  onBeforeRouteLeave(canDiscard)
  onBeforeRouteUpdate((to, from) => to.path === from.path || canDiscard())
  watch(
    dirty,
    (value) => {
      if (value) window.addEventListener('beforeunload', beforeUnload)
      else window.removeEventListener('beforeunload', beforeUnload)
    },
    { immediate: true },
  )
  onBeforeUnmount(() => window.removeEventListener('beforeunload', beforeUnload))
  return canDiscard
}
