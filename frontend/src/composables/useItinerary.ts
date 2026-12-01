/**
 * The visitor's saved stops ("Add to itinerary"). Kept only in this browser (no account, nothing sent until the
 * visitor plans). The Plan page passes them to the existing planner API as preferred stops; there is no second
 * route planner.
 */
import { computed, ref } from 'vue'

export interface SavedStop {
  kind: 'place' | 'event'
  slug: string
  name: string
}

const KEY = 'stacknova.itinerary.v1'
export const MAX_SAVED = 8 // the planner accepts up to 8 saved places and 8 saved events

function load(): SavedStop[] {
  try {
    const parsed: unknown = JSON.parse(globalThis.localStorage?.getItem(KEY) ?? '[]')
    if (!Array.isArray(parsed)) return []
    return parsed.filter(
      (s): s is SavedStop =>
        !!s &&
        (s.kind === 'place' || s.kind === 'event') &&
        typeof s.slug === 'string' &&
        /^[a-z0-9]+(-[a-z0-9]+)*$/.test(s.slug) &&
        typeof s.name === 'string',
    )
  } catch {
    return []
  }
}

const stops = ref<SavedStop[]>(load())

function persist() {
  try {
    globalThis.localStorage?.setItem(KEY, JSON.stringify(stops.value))
  } catch {
    // Private mode or blocked storage: the list still works for this visit.
  }
}

export function useItinerary() {
  function has(kind: SavedStop['kind'], slug: string): boolean {
    return stops.value.some((s) => s.kind === kind && s.slug === slug)
  }
  function full(kind: SavedStop['kind']): boolean {
    return stops.value.filter((s) => s.kind === kind).length >= MAX_SAVED
  }
  function add(stop: SavedStop): boolean {
    if (has(stop.kind, stop.slug)) return true
    if (full(stop.kind)) return false
    stops.value = [...stops.value, stop]
    persist()
    return true
  }
  function remove(kind: SavedStop['kind'], slug: string) {
    stops.value = stops.value.filter((s) => !(s.kind === kind && s.slug === slug))
    persist()
  }
  function toggle(stop: SavedStop): boolean {
    if (has(stop.kind, stop.slug)) {
      remove(stop.kind, stop.slug)
      return true
    }
    return add(stop)
  }
  function clear() {
    stops.value = []
    persist()
  }
  return {
    stops: computed(() => stops.value),
    places: computed(() => stops.value.filter((s) => s.kind === 'place').map((s) => s.slug)),
    events: computed(() => stops.value.filter((s) => s.kind === 'event').map((s) => s.slug)),
    has,
    full,
    add,
    remove,
    toggle,
    clear,
  }
}

/** Test helper: reload from storage. */
export function reloadItinerary() {
  stops.value = load()
}
