/**
 * Curated guided experiences. A stop appears to visitors only when a PUBLISHED place with that slug exists, so the
 * public content and location of every visible stop have passed municipal review. Unpublished or missing stops are
 * simply left out; nothing here supplies coordinates or text of its own.
 *
 * The order is a suggested sequence, not a walking route: the planner and map show straight-line distances only,
 * because no street routing data has been verified (docs/IMMERSIVE_GJAKOVA_MASTER_PLAN.md).
 *
 * The pilot import (backend/app/heritage/pilot.py) creates these places as drafts with exactly these slugs; they
 * appear in the tour once municipal approvers publish them. Order: neighbouring sites first (OSM positions).
 */
export interface HeritageTour {
  id: string
  titleKey: string
  leadKey: string
  stops: readonly string[]
  /** Set for an approved tour from the API: its resolved title/summary and the public tour page. */
  title?: string
  lead?: string
  apiSlug?: string
  totalStops?: number
  /** Official stop number by place slug (an official tour may list stops that have no place yet). */
  positions?: Record<string, number>
}

export const HERITAGE_TOURS: readonly HeritageTour[] = [
  {
    id: 'historic-gjakova',
    titleKey: 'tour.historic.title',
    leadKey: 'tour.historic.lead',
    stops: ['xhamia-e-hadumit', 'carshia-e-madhe', 'kulla-e-sahatit', 'muzeu-etnografik-gjakove'],
  },
]

export function tourStops<T extends { slug: string }>(tour: HeritageTour, published: readonly T[]): T[] {
  return tour.stops.flatMap((slug) => published.filter((p) => p.slug === slug).slice(0, 1))
}
