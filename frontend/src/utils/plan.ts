/**
 * Planner form state, its shareable URL form, and time helpers. Pure functions (unit-tested).
 *
 * Privacy: a visitor's own location is never written to the URL; a shared plan that started "at my location"
 * asks the next person for theirs (or falls back to the town centre).
 */
import type { LocationQuery } from 'vue-router'
import { eventCategories, type EventCategory } from '@/services/eventsApi'
import { ApiError } from '@/services/http'
import type { Pace, PlanRequest } from '@/types/api'

export const MINUTE_OPTIONS = [60, 120, 180, 240, 360] as const
export const PACES: Pace[] = ['relaxed', 'normal', 'quick']
export const PLAN_TIMEZONE = 'Europe/Belgrade' // the municipality's time zone (backend TIMEZONE)

export interface PlanForm {
  minutes: number
  categories: string[]
  start: 'centre' | 'location' | 'place'
  startPlace: string
  when: 'now' | 'later'
  at: string // "YYYY-MM-DDTHH:MM", local time in Gjakova
  offset: 'earlier' | 'later' | ''
  pace: Pace
  wheelchair: boolean
  includeEvents: boolean
  eventCategories: EventCategory[]
}

export function defaultForm(): PlanForm {
  return {
    minutes: 120,
    categories: [],
    start: 'centre',
    startPlace: '',
    when: 'now',
    at: '',
    offset: '',
    pace: 'normal',
    wheelchair: false,
    includeEvents: false,
    eventCategories: [],
  }
}

const first = (value: LocationQuery[string] | undefined): string | undefined =>
  (Array.isArray(value) ? value[0] : value) ?? undefined

export function formFromQuery(query: LocationQuery): PlanForm {
  const form = defaultForm()
  const minutes = Number(first(query.minutes))
  if (Number.isInteger(minutes) && minutes >= 30 && minutes <= 720) form.minutes = minutes
  const categories = first(query.interests)
  if (categories) form.categories = categories.split(',').filter((c) => /^[a-z0-9]+(-[a-z0-9]+)*$/.test(c))
  const start = first(query.start)
  if (start === 'location') form.start = 'location'
  const from = first(query.from)
  if (start === 'place' && from && /^[a-z0-9]+(-[a-z0-9]+)*$/.test(from)) {
    form.start = 'place'
    form.startPlace = from
  }
  const at = first(query.at)
  if (at && /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(at)) {
    form.when = 'later'
    form.at = at
    const offset = first(query.offset)
    if (offset === 'earlier' || offset === 'later') form.offset = offset
  }
  const pace = first(query.pace)
  if (PACES.includes(pace as Pace)) form.pace = pace as Pace
  form.wheelchair = first(query.wheelchair) === '1'
  form.includeEvents = first(query.events) === '1'
  if (form.includeEvents) {
    const selected = new Set(first(query.event_categories)?.split(','))
    form.eventCategories = eventCategories.filter((category) => selected.has(category))
  }
  return form
}

export function queryFromForm(form: PlanForm): Record<string, string> {
  const query: Record<string, string> = { minutes: String(form.minutes) }
  if (form.categories.length) query.interests = [...form.categories].sort().join(',')
  if (form.start !== 'centre') query.start = form.start
  if (form.start === 'place' && form.startPlace) query.from = form.startPlace
  if (form.when === 'later' && form.at) {
    query.at = form.at
    if (form.offset) query.offset = form.offset
  }
  if (form.pace !== 'normal') query.pace = form.pace
  if (form.wheelchair) query.wheelchair = '1'
  if (form.includeEvents) {
    query.events = '1'
    if (form.eventCategories.length) query.event_categories = [...form.eventCategories].sort().join(',')
  }
  return query
}

/** Offset of `timeZone` from UTC at `instant`, in minutes (e.g. +60 for Gjakova in winter). */
export function zoneOffsetMinutes(instant: Date, timeZone: string): number {
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat('en-US', {
      timeZone,
      hourCycle: 'h23',
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    })
      .formatToParts(instant)
      .map((p) => [p.type, p.value]),
  )
  const asUtc = Date.UTC(
    +parts.year!,
    +parts.month! - 1,
    +parts.day!,
    +parts.hour!,
    +parts.minute!,
    +parts.second!,
  )
  return Math.round((asUtc - instant.getTime()) / 60_000)
}

/** "2026-11-16T10:00" in Gjakova → exact instant as an ISO string (UTC), correct across daylight-saving changes. */
export function localInstants(local: string, timeZone: string = PLAN_TIMEZONE): string[] {
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d{1,3})?)?$/.test(local)) return []
  const guess = Date.parse(local + 'Z')
  if (!Number.isFinite(guess) || new Date(guess).toISOString().slice(0, local.length) !== local) return []
  const day = 24 * 60 * 60_000
  const offsets = new Set(
    [guess - day, guess, guess + day].map((time) => zoneOffsetMinutes(new Date(time), timeZone)),
  )
  return [...offsets]
    .map((offset) => guess - offset * 60_000)
    .filter((time) => time + zoneOffsetMinutes(new Date(time), timeZone) * 60_000 === guess)
    .sort((a, b) => a - b)
    .map((time) => new Date(time).toISOString())
}

export function localToInstant(
  local: string,
  timeZone = PLAN_TIMEZONE,
  occurrence: PlanForm['offset'] = '',
): string {
  const options = localInstants(local, timeZone)
  if (options.length === 0) throw new ApiError('invalid_local_start', '', null)
  if (options.length > 1 && !occurrence) throw new ApiError('ambiguous_local_start', '', null)
  return occurrence === 'later' ? options.at(-1)! : options[0]!
}

export function toRequest(
  form: PlanForm,
  location: { latitude: number; longitude: number } | null,
): PlanRequest {
  let start: PlanRequest['start'] = { type: 'centre' }
  if (form.start === 'place' && form.startPlace) start = { type: 'place', slug: form.startPlace }
  if (form.start === 'location' && location) start = { type: 'location', ...location }
  return {
    minutes: form.minutes,
    categories: form.categories,
    start,
    start_at: form.when === 'later' && form.at ? localToInstant(form.at, PLAN_TIMEZONE, form.offset) : null,
    pace: form.pace,
    mode: 'walking',
    wheelchair: form.wheelchair,
    ...(form.includeEvents ? { include_events: true, event_categories: form.eventCategories } : {}),
  }
}

/** "10:05" in the plan's time zone, whatever the visitor's device is set to. */
export function clock(iso: string, locale: string, timeZone: string, showOffset = false): string {
  const instant = new Date(iso)
  return new Intl.DateTimeFormat(locale === 'sq' ? 'sq-AL' : 'en-GB', {
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
    timeZone,
    second: instant.getUTCSeconds() || instant.getUTCMilliseconds() ? '2-digit' : undefined,
    timeZoneName: showOffset ? 'shortOffset' : undefined,
  }).format(instant)
}

export function durationParts(minutes: number): { hours: number; minutes: number } {
  return { hours: Math.floor(minutes / 60), minutes: minutes % 60 }
}
