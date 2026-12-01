/** Street imagery: only approved, licensed, true 2:1 municipal panoramas are ever offered. */
import { afterEach, describe, expect, it, vi } from 'vitest'
import { MunicipalPanoramas, nearestScene, validPanorama, type MunicipalPanoramaEntry } from './streetImagery'

const entry = (extra: Partial<MunicipalPanoramaEntry> = {}): MunicipalPanoramaEntry => ({
  id: 'hadum-courtyard',
  latitude: 42.379204,
  longitude: 20.427291,
  heading: 90,
  title_sq: 'Oborri i Xhamisë së Hadumit',
  title_en: 'Hadum Mosque courtyard',
  image: '/panoramas/hadum-courtyard.webp',
  attribution: 'Komuna e Gjakovës',
  licence: 'All rights reserved, published with permission',
  captured_at: '2026-12-01',
  approved: true,
  width: 8000,
  height: 4000,
  ...extra,
})

afterEach(() => vi.unstubAllGlobals())

describe('municipal panoramas', () => {
  it('accepts only approved, attributed, licensed 2:1 images from the panorama folder', () => {
    expect(validPanorama(entry())).toBe(true)
    expect(validPanorama(entry({ approved: false }))).toBe(false)
    expect(validPanorama(entry({ attribution: ' ' }))).toBe(false)
    expect(validPanorama(entry({ licence: '' }))).toBe(false)
    expect(validPanorama(entry({ height: 3000 }))).toBe(false) // an ordinary photo is never shown as 360°
    expect(validPanorama(entry({ image: 'https://example.org/x.jpg' }))).toBe(false)
  })

  it('serves scenes by area and by id, and the nearest one within the radius', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => ({ ok: true, json: async () => [entry(), entry({ id: 'draft', approved: false })] })),
    )
    const provider = new MunicipalPanoramas()
    expect((await provider.coverage([42.37, 20.42, 42.39, 20.44])).map((s) => s.id)).toEqual([
      'hadum-courtyard',
    ])
    expect(await provider.coverage([42.0, 20.0, 42.1, 20.1])).toEqual([])
    expect((await provider.scene('hadum-courtyard'))?.title.en).toBe('Hadum Mosque courtyard')
    expect(await provider.scene('draft')).toBeNull()
    expect((await nearestScene([42.37925, 20.42729], 30, [provider]))?.id).toBe('hadum-courtyard')
    expect(await nearestScene([42.3805, 20.4281], 30, [provider])).toBeNull() // ~150 m away: "no imagery here"
  })

  it('treats a missing or broken manifest as no imagery', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => ({ ok: false, json: async () => ({}) })),
    )
    expect(await new MunicipalPanoramas().coverage([-90, -180, 90, 180])).toEqual([])
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => Promise.reject(new Error('offline'))),
    )
    expect(await new MunicipalPanoramas().coverage([-90, -180, 90, 180])).toEqual([])
  })
})
