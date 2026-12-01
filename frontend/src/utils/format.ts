/** Small presentation helpers. Pure functions, unit-tested. */

/** "09:00:00" → "09:00". */
export function hhmm(time: string | null | undefined): string {
  return time ? time.slice(0, 5) : ''
}

/** Straight-line distance for "nearby": metres below 1 km, otherwise kilometres with one decimal. */
export function distanceParts(meters: number): { key: 'place.distance' | 'place.distanceKm'; n: string } {
  if (meters < 1000) return { key: 'place.distance', n: String(Math.round(meters / 10) * 10) }
  return { key: 'place.distanceKm', n: (meters / 1000).toFixed(1) }
}

/** "2026-12-25" → localised long date, interpreted as a calendar date (no time-zone shift). */
export function formatDate(isoDate: string, locale: string): string {
  const [y, m, d] = isoDate.slice(0, 10).split('-').map(Number)
  return new Intl.DateTimeFormat(locale === 'sq' ? 'sq-AL' : 'en-GB', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
    timeZone: 'UTC',
  }).format(new Date(Date.UTC(y!, (m ?? 1) - 1, d ?? 1)))
}

/** Timestamp → short localised date and time. */
export function formatDateTime(iso: string, locale: string): string {
  return new Intl.DateTimeFormat(locale === 'sq' ? 'sq-AL' : 'en-GB', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(iso))
}

/** Monday-based weekday (0–6) of a date in the given IANA time zone. */
export function weekdayIn(timeZone: string, now: Date = new Date()): number {
  const name = new Intl.DateTimeFormat('en-US', { weekday: 'short', timeZone }).format(now)
  return ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].indexOf(name)
}

/** Groups weekly slots by weekday, Monday first, keeping days without slots (shown as closed). */
export function groupByWeekday<T extends { weekday: number; opens_at: string }>(slots: T[]): T[][] {
  const days: T[][] = Array.from({ length: 7 }, () => [])
  for (const slot of [...slots].sort((a, b) => a.opens_at.localeCompare(b.opens_at))) {
    days[slot.weekday]?.push(slot)
  }
  return days
}
