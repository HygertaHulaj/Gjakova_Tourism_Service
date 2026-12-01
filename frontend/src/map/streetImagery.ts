/**
 * Street-level imagery behind one interface, so sources can be added without touching the walk or the map:
 *
 * - `municipal`: authorised 360° panoramas hosted by the Municipality itself. They are read from
 *   `/panoramas/manifest.json`; only entries marked approved, with a licence and attribution, are ever shown.
 *   The manifest ships empty: no panorama has been supplied or authorised yet.
 * - Further providers (for example Mapillary, CC BY-SA, once coverage and quality are checked for the bazaar) implement
 *   the same interface. Their tokens stay on the server.
 *
 * Rules: a conventional photograph is never presented as a 360° panorama; a gap is shown as "no street imagery here";
 * every scene carries its attribution and licence.
 */
import { metresBetween, type LatLngPair } from '@/services/routesApi'

export type SceneKind = 'panorama-360'

export interface StreetScene {
  id: string
  provider: string
  kind: SceneKind
  position: LatLngPair
  /** Compass direction (degrees) of the panorama's centre column, so it opens facing the right way. */
  heading: number
  title: { sq: string; en: string }
  /** Equirectangular image URL (2:1). */
  imageUrl: string
  attribution: string
  licence: string
  capturedAt: string | null
}

export interface StreetImageryProvider {
  readonly id: string
  /** Scenes inside the bounding box [minLat, minLng, maxLat, maxLng]. */
  coverage(bbox: [number, number, number, number]): Promise<StreetScene[]>
  scene(id: string): Promise<StreetScene | null>
  attribution(): string
}

/** One entry of public/panoramas/manifest.json. */
export interface MunicipalPanoramaEntry {
  id: string
  latitude: number
  longitude: number
  heading?: number
  title_sq: string
  title_en: string
  image: string
  /** Who holds the rights and authorised publication (e.g. "Komuna e Gjakovës"). */
  attribution: string
  licence: string
  captured_at?: string | null
  /** Set only after a municipal reviewer has confirmed the image, its rights and its position. */
  approved: boolean
  /** Must be 2:1 equirectangular; anything else is rejected, never stretched into a fake panorama. */
  width: number
  height: number
}

export function validPanorama(entry: MunicipalPanoramaEntry): boolean {
  return (
    entry.approved === true &&
    !!entry.attribution?.trim() &&
    !!entry.licence?.trim() &&
    Number.isFinite(entry.latitude) &&
    Number.isFinite(entry.longitude) &&
    entry.width > 0 &&
    Math.abs(entry.width / entry.height - 2) < 0.01 &&
    /^\/panoramas\/[\w./-]+\.(jpe?g|webp|png)$/i.test(entry.image)
  )
}

export class MunicipalPanoramas implements StreetImageryProvider {
  readonly id = 'municipal'
  private entries: Promise<StreetScene[]> | null = null

  constructor(private readonly manifestUrl = '/panoramas/manifest.json') {}

  private load(): Promise<StreetScene[]> {
    this.entries ??= fetch(this.manifestUrl)
      .then((response) => (response.ok ? response.json() : []))
      .then((data: unknown) =>
        (Array.isArray(data) ? (data as MunicipalPanoramaEntry[]) : []).filter(validPanorama).map((e) => ({
          id: e.id,
          provider: this.id,
          kind: 'panorama-360' as const,
          position: [e.latitude, e.longitude] as LatLngPair,
          heading: e.heading ?? 0,
          title: { sq: e.title_sq, en: e.title_en },
          imageUrl: e.image,
          attribution: e.attribution,
          licence: e.licence,
          capturedAt: e.captured_at ?? null,
        })),
      )
      .catch(() => [])
    return this.entries
  }

  async coverage([minLat, minLng, maxLat, maxLng]: [number, number, number, number]) {
    return (await this.load()).filter(
      (s) =>
        s.position[0] >= minLat &&
        s.position[0] <= maxLat &&
        s.position[1] >= minLng &&
        s.position[1] <= maxLng,
    )
  }

  async scene(id: string) {
    return (await this.load()).find((s) => s.id === id) ?? null
  }

  attribution() {
    return 'Komuna e Gjakovës'
  }
}

/** Providers in order of preference. Add new sources here. */
export const streetImageryProviders: StreetImageryProvider[] = [new MunicipalPanoramas()]

/** The nearest scene within `radius` metres of `p`, from any provider. */
export async function nearestScene(
  p: LatLngPair,
  radius = 30,
  providers: StreetImageryProvider[] = streetImageryProviders,
): Promise<StreetScene | null> {
  const d = radius / 111_320
  const bbox: [number, number, number, number] = [p[0] - d, p[1] - d * 1.4, p[0] + d, p[1] + d * 1.4]
  let best: StreetScene | null = null
  let bestD = radius
  for (const provider of providers) {
    for (const scene of await provider.coverage(bbox)) {
      const m = metresBetween(p, scene.position)
      if (m <= bestD) [best, bestD] = [scene, m]
    }
  }
  return best
}
