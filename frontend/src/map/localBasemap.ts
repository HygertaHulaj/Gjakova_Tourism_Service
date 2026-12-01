/**
 * The local (offline) basemap for the 2D map, drawn from OpenStreetMap extracts shipped with the site:
 *   /maps/gjakova-region.geojson   roads, rivers, lakes and village names around Gjakova (Fshaj, Kusar, Shkugza)
 *   /maps/central-gjakova.geojson  the detailed old town: streets, buildings, parks, the Krena river
 * Both are © OpenStreetMap contributors (ODbL); see public/maps/SOURCE.txt.
 *
 * The 2D map prefers online tiles and falls back to this automatically (see TileFallback); a build can also be
 * offline-only (VITE_MAP_LOCAL_EXTRACT=true, or a production build without a tile server).
 */
import L from 'leaflet'

export const LOCAL_LAYERS = ['/maps/gjakova-region.geojson', '/maps/central-gjakova.geojson'] as const
export const LAND_COLOUR = '#eee4d4'

export function localStyle(kind: string | undefined): L.PathOptions {
  switch (kind) {
    case 'road-major':
      return { color: '#fffaf0', weight: 4 }
    case 'road-minor':
      return { color: '#fffaf0', weight: 2 }
    case 'track':
      return { color: '#c9b79f', weight: 1.5, dashArray: '4 4' }
    case 'river':
      return { color: '#6fa9b2', weight: 5 }
    case 'stream':
      return { color: '#8fbcc2', weight: 1.5 }
    case 'water':
      return { color: '#6fa9b2', fillColor: '#a9cfd4', fillOpacity: 0.9, weight: 1 }
    case 'street':
      return { color: '#fffaf0', weight: 3 }
    case 'park':
      return { color: '#a3bb87', fillColor: '#bfd2a6', fillOpacity: 0.7, weight: 1 }
    default:
      return { color: '#b6997e', fillColor: '#cdb398', fillOpacity: 0.6, weight: 1 }
  }
}

function label(name: string, kind: string): L.DivIcon {
  const span = document.createElement('span') // textContent: names are data, never HTML
  span.className = `sn-place-label sn-place-label--${kind}`
  span.textContent = name
  return L.divIcon({ className: 'sn-place-label-wrap', html: span, iconSize: undefined })
}

/** Draws the local extracts under the markers. A missing file is skipped (the central one is always shipped). */
export async function addLocalBasemap(map: L.Map, fetcher: typeof fetch = fetch): Promise<number> {
  map.getContainer().style.background = LAND_COLOUR
  map.attributionControl.addAttribution(
    '<a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a>',
  )
  const renderer = L.canvas()
  let drawn = 0
  for (const url of LOCAL_LAYERS) {
    try {
      const response = await fetcher(url)
      if (!response.ok) continue
      const data = await response.json()
      L.geoJSON(data, {
        style: (feature) => localStyle(feature?.properties?.kind),
        pointToLayer: (feature, at) =>
          L.marker(at, {
            icon: label(
              String(feature.properties?.name ?? ''),
              String(feature.properties?.place ?? 'village'),
            ),
            interactive: false,
            keyboard: false,
          }),
        interactive: false,
      })
        .eachLayer((layer) => {
          if (layer instanceof L.Path) layer.options.renderer = renderer
        })
        .addTo(map)
      drawn++
    } catch (error) {
      console.warn('Local map data could not load', url, error)
    }
  }
  return drawn
}

/** Decides when online tiles have failed: several errors before any tile loaded, or the browser is offline. */
export class TileFallback {
  private loaded = 0
  private failed = 0
  constructor(private readonly threshold = 2) {}
  load() {
    this.loaded++
  }
  /** Returns true when the map should switch to the local basemap. */
  error(): boolean {
    this.failed++
    return this.loaded === 0 && this.failed >= this.threshold
  }
}
