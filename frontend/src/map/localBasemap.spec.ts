/** The 2D map switches to the local OpenStreetMap extracts only when online tiles really fail. */
import { describe, expect, it } from 'vitest'
import { LOCAL_LAYERS, localStyle, TileFallback } from './localBasemap'

describe('tile fallback', () => {
  it('switches after repeated errors before any tile loaded', () => {
    const fallback = new TileFallback()
    expect(fallback.error()).toBe(false)
    expect(fallback.error()).toBe(true)
  })

  it('keeps online tiles once some have loaded (a few missing tiles are not an outage)', () => {
    const fallback = new TileFallback()
    fallback.load()
    expect(fallback.error()).toBe(false)
    expect(fallback.error()).toBe(false)
    expect(fallback.error()).toBe(false)
  })
})

describe('local basemap', () => {
  it('draws the region under the detailed old town', () => {
    expect(LOCAL_LAYERS).toEqual(['/maps/gjakova-region.geojson', '/maps/central-gjakova.geojson'])
  })

  it('styles every kind the extracts contain', () => {
    expect(localStyle('road-major').weight).toBeGreaterThan(localStyle('road-minor').weight!)
    expect(localStyle('track').dashArray).toBeTruthy()
    expect(localStyle('water').fillOpacity).toBeGreaterThan(0)
    expect(localStyle('river').weight).toBeGreaterThan(localStyle('stream').weight!)
    expect(localStyle('building').fillColor).toBe('#cdb398')
  })
})
