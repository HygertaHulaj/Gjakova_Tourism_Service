/**
 * Map configuration (ADR-35). The basemap is configurable at build time, so the production tile source can be
 * chosen by the Municipality without code changes:
 *
 *   VITE_MAP_TILE_URL          XYZ raster template, e.g. https://tiles.example.org/{z}/{x}/{y}.png
 *   VITE_MAP_TILE_ATTRIBUTION  HTML attribution required by the provider (always shown)
 *   VITE_MAP_MAX_ZOOM          highest zoom the provider serves
 *
 * The default is OpenStreetMap's public tile server, which is acceptable for development only: its usage
 * policy forbids heavy use, and a production website counts as such (docs/MAPS.md).
 */

export interface BasemapConfig {
  url: string
  attribution: string
  maxZoom: number
}

export const OSM_DEVELOPMENT_TILES: BasemapConfig = {
  url: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
  attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
  maxZoom: 19,
}

export function basemapConfig(env: Record<string, string | undefined> = import.meta.env): BasemapConfig {
  const maxZoom = Number(env.VITE_MAP_MAX_ZOOM)
  return {
    url: env.VITE_MAP_TILE_URL || OSM_DEVELOPMENT_TILES.url,
    attribution: env.VITE_MAP_TILE_ATTRIBUTION || OSM_DEVELOPMENT_TILES.attribution,
    maxZoom:
      Number.isInteger(maxZoom) && maxZoom > 0 && maxZoom <= 22 ? maxZoom : OSM_DEVELOPMENT_TILES.maxZoom,
  }
}

/** Initial view before markers load: the town centre (approximate; only used to position the camera). */
export const DEFAULT_CENTER: [number, number] = [42.3803, 20.4308]
export const DEFAULT_ZOOM = 15
/** Places within this distance are offered as "nearby" in the preview card. */
export const NEARBY_RADIUS_METERS = 3000
