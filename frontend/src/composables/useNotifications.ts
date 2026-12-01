import { reactive, readonly } from 'vue'

export type NoticeTone = 'success' | 'error' | 'warning' | 'info'
interface Notice {
  id: number
  tone: NoticeTone
  message: string
}

const notices = reactive<Notice[]>([])
const timers = new Map<number, ReturnType<typeof setTimeout>>()
let nextId = 0

function pause(id: number) {
  clearTimeout(timers.get(id))
  timers.delete(id)
}

function dismiss(id: number) {
  pause(id)
  const index = notices.findIndex((notice) => notice.id === id)
  if (index >= 0) notices.splice(index, 1)
}

function resume(id: number) {
  pause(id)
  const notice = notices.find((item) => item.id === id)
  if (notice?.tone === 'success' || notice?.tone === 'info') {
    timers.set(
      id,
      setTimeout(() => dismiss(id), 6500),
    )
  }
}

function notify(tone: NoticeTone, message: string) {
  if (!message || notices.some((notice) => notice.tone === tone && notice.message === message)) return
  if (notices.length >= 3) dismiss(notices[0]!.id)
  const id = ++nextId
  notices.push({ id, tone, message })
  resume(id)
}

export function useNotifications() {
  return { notices: readonly(notices), notify, dismiss, pause, resume }
}
