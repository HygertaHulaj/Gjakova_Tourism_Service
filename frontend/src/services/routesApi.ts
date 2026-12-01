import type { AppLocale } from '@/i18n'
import { http } from './http'

/** (latitude, longitude) */
export type LatLngPair = [number, number]

export interface RouteSegment {
  name: string | null
  highway: string | null
  distance_m: number
  steps: boolean
  connector: boolean
  start: number
  end: number
}

export type InstructionType = 'depart' | 'turn' | 'continue' | 'arrive'

export interface RouteInstruction {
  type: InstructionType
  modifier: string | null
  street: string | null
  distance_m: number
  index: number
}

/** A walking route along mapped pedestrian ways (never a straight line). */
export interface WalkingRoute {
  provider: string
  attribution: string
  distance_m: number
  duration_min: number
  geometry: LatLngPair[]
  segments: RouteSegment[]
  instructions: RouteInstruction[]
  steps_avoided: boolean
}

export type RouteUnavailableReason = 'outside_coverage' | 'not_connected'

export interface TourLeg {
  from_position: number
  to_position: number
  route: WalkingRoute | null
  unavailable: RouteUnavailableReason | null
}

export interface TourRoute {
  slug: string
  legs: TourLeg[]
  distance_m: number
  duration_min: number
  complete: boolean
}

const point = (p: LatLngPair) => `${p[0].toFixed(6)},${p[1].toFixed(6)}`

export const routesApi = {
  async walking(from: LatLngPair, to: LatLngPair, accessible = false): Promise<WalkingRoute> {
    const params = { from: point(from), to: point(to), accessible }
    return (await http.get<WalkingRoute>('/public/routes/walking', { params })).data
  },
  async tour(lang: AppLocale, slug: string, accessible = false): Promise<TourRoute> {
    const params = { lang, accessible }
    return (await http.get<TourRoute>(`/public/routes/tours/${encodeURIComponent(slug)}`, { params })).data
  },
}

export function formatDistance(metres: number, locale: AppLocale): string {
  if (metres < 1000) return `${Math.max(5, Math.round(metres / 5) * 5)} m`
  return `${(metres / 1000).toLocaleString(locale === 'sq' ? 'sq-AL' : 'en-GB', { maximumFractionDigits: 1 })} km`
}

/** Metres between two points (equirectangular; accurate to well under 1% at city scale). */
export function metresBetween(a: LatLngPair, b: LatLngPair): number {
  const lat = (((a[0] + b[0]) / 2) * Math.PI) / 180
  const dy = (b[0] - a[0]) * 111_320
  const dx = (b[1] - a[1]) * 111_320 * Math.cos(lat)
  return Math.hypot(dx, dy)
}

/** Closest point on the route polyline: distance off the route and the vertex index just before it. */
export function nearestOnRoute(
  route: LatLngPair[],
  p: LatLngPair,
): { offRoute: number; index: number; along: number } {
  let best = { offRoute: Infinity, index: 0, along: 0 }
  let walked = 0
  for (let i = 0; i < route.length - 1; i++) {
    const a = route[i]!
    const b = route[i + 1]!
    const lat = (((a[0] + b[0]) / 2) * Math.PI) / 180
    const kx = 111_320 * Math.cos(lat)
    const ky = 111_320
    const bx = (b[1] - a[1]) * kx
    const by = (b[0] - a[0]) * ky
    const px = (p[1] - a[1]) * kx
    const py = (p[0] - a[0]) * ky
    const length2 = bx * bx + by * by
    const t = length2 > 0 ? Math.max(0, Math.min(1, (px * bx + py * by) / length2)) : 0
    const d = Math.hypot(px - t * bx, py - t * by)
    if (d < best.offRoute) best = { offRoute: d, index: i, along: walked + t * Math.sqrt(length2) }
    walked += Math.sqrt(length2)
  }
  return best
}

export async function fetchWalkNetwork(): Promise<import('@/map/walkEngine').NetworkData> {
  return (await http.get<import('@/map/walkEngine').NetworkData>('/public/routes/network')).data
}
