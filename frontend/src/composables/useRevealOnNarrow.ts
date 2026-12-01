/**
 * List-and-editor pages show the editor beside the list on wide screens, but below it on phones. After the user
 * picks an item there, scroll the editor into view so the tap visibly does something.
 * `refName` is the template ref of the editor element.
 */
import { nextTick, useTemplateRef } from 'vue'

export function useRevealOnNarrow(refName: string, breakpoint = '(min-width: 1024px)') {
  const target = useTemplateRef<HTMLElement>(refName)
  async function reveal() {
    await nextTick()
    if (typeof window === 'undefined' || window.matchMedia?.(breakpoint)?.matches) return
    const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches
    target.value?.scrollIntoView?.({ behavior: reduce ? 'auto' : 'smooth', block: 'start' })
  }
  return { reveal }
}
