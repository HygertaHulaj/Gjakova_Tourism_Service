/** Geometry helpers for the map. Pure functions; distances are straight lines, never walking routes. */

export interface LatLng {
  latitude: number
  longitude: number
}

const EARTH_RADIUS_METERS = 6_371_000

export function distanceMeters(a: LatLng, b: LatLng): number {
  const toRad = (deg: number) => (deg * Math.PI) / 180
  const dLat = toRad(b.latitude - a.latitude)
  const dLng = toRad(b.longitude - a.longitude)
  const h =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(a.latitude)) * Math.cos(toRad(b.latitude)) * Math.sin(dLng / 2) ** 2
  return 2 * EARTH_RADIUS_METERS * Math.asin(Math.sqrt(h))
}

/** The closest items to `origin` within `radius`, nearest first (the origin itself excluded by identity). */
export function nearest<T extends LatLng>(items: T[], origin: LatLng, { limit = 3, radius = Infinity } = {}) {
  return items
    .filter((item) => item !== origin)
    .map((item) => ({ item, meters: distanceMeters(origin, item) }))
    .filter(({ meters }) => meters <= radius)
    .sort((a, b) => a.meters - b.meters)
    .slice(0, limit)
}

/** [[south, west], [north, east]] of the items, or null when there are none. */
export function boundsOf(items: LatLng[]): [[number, number], [number, number]] | null {
  if (!items.length) return null
  const lats = items.map((i) => i.latitude)
  const lngs = items.map((i) => i.longitude)
  return [
    [Math.min(...lats), Math.min(...lngs)],
    [Math.max(...lats), Math.max(...lngs)],
  ]
}
