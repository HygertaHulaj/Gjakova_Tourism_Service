/**
 * A visitor's progress through a guided tour, kept only in this browser (no account needed): the current stop,
 * paused or not, and completion. Shared by the tour page and the map, so leaving one and opening the other resumes
 * at the same stop.
 */
import { ref } from 'vue'

export interface TourProgress {
  position: number // 1-based stop position
  paused: boolean
  completed: boolean
  started: boolean
}

const KEY = 'stacknova.tour-progress.v1'
const SLUG = /^[a-z0-9]+(-[a-z0-9]+)*$/

function load(): Record<string, TourProgress> {
  try {
    const parsed: unknown = JSON.parse(globalThis.localStorage?.getItem(KEY) ?? '{}')
    if (!parsed || typeof parsed !== 'object') return {}
    return Object.fromEntries(
      Object.entries(parsed as Record<string, TourProgress>).filter(
        ([slug, p]) => SLUG.test(slug) && p && Number.isInteger(p.position) && p.position >= 1,
      ),
    )
  } catch {
    return {}
  }
}

const state = ref<Record<string, TourProgress>>(load())

function save() {
  try {
    globalThis.localStorage?.setItem(KEY, JSON.stringify(state.value))
  } catch {
    // Private mode: progress still works for this visit.
  }
}

export function useTourProgress() {
  function get(slug: string): TourProgress {
    return state.value[slug] ?? { position: 1, paused: false, completed: false, started: false }
  }
  function set(slug: string, next: Partial<TourProgress>) {
    state.value = { ...state.value, [slug]: { ...get(slug), ...next } }
    save()
  }
  return {
    get,
    start: (slug: string, position = get(slug).position) =>
      set(slug, { started: true, paused: false, completed: false, position }),
    go: (slug: string, position: number) => set(slug, { position, started: true, completed: false }),
    pause: (slug: string) => set(slug, { paused: true }),
    resume: (slug: string) => set(slug, { paused: false, started: true }),
    complete: (slug: string) => set(slug, { completed: true, paused: false }),
    restart: (slug: string) => set(slug, { position: 1, paused: false, completed: false, started: true }),
  }
}

export function reloadTourProgress() {
  state.value = load()
}
