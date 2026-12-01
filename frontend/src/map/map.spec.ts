import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import App from '@/App.vue'
import LeafletMap from '@/components/map/LeafletMap.vue'
import { i18n, setLocale } from '@/i18n'
import { installGuards, routes } from '@/router'
import { publicApi } from '@/services/publicApi'
import type { MapMarker } from '@/types/api'
import { basemapConfig, OSM_DEVELOPMENT_TILES } from './config'
import { boundsOf, distanceMeters, nearest } from './geo'

vi.mock('@/services/publicApi', () => ({
  publicApi: { categories: vi.fn(), map: vi.fn(), place: vi.fn().mockRejectedValue(new Error('offline')) },
}))
vi.mock('@/services/toursApi', async (original) => ({
  ...(await original<typeof import('@/services/toursApi')>()),
  toursApi: { list: vi.fn().mockResolvedValue([]), get: vi.fn() },
}))
vi.mock('@/services/routesApi', async (original) => ({
  ...(await original<typeof import('@/services/routesApi')>()),
  routesApi: { tour: vi.fn().mockResolvedValue(null), walking: vi.fn() },
}))
vi.mock('@/services/eventsApi', async (original) => ({
  ...(await original<typeof import('@/services/eventsApi')>()),
  eventsApi: { list: vi.fn().mockResolvedValue([]) },
}))
vi.mock('@/services/adminApi', () => ({ adminApi: { me: vi.fn().mockRejectedValue(new Error('anon')) } }))

const marker = (
  slug: string,
  name: string,
  latitude: number,
  longitude: number,
  extra: Partial<MapMarker> = {},
) =>
  ({
    slug,
    name,
    short_description: `${name} short`,
    category: { slug: 'heritage', name: 'Heritage' },
    category_icon: 'landmark',
    latitude,
    longitude,
    visit_duration_minutes: 30,
    is_free: true,
    wheelchair_access: 'unknown',
    is_demo: false,
    thumbnail: null,
    thumbnail_alt: '',
    ...extra,
  }) satisfies MapMarker

// ~ 0.001° latitude ≈ 111 m
const bridge = marker('old-bridge', 'Old Bridge', 42.38, 20.43)
const tower = marker('stone-tower', 'Stone Tower', 42.383, 20.43) // ≈ 330 m north
const museum = marker('town-museum', 'Town Museum', 42.39, 20.43, {
  thumbnail: '/media/m/sm.webp',
  thumbnail_alt: 'Museum',
})
const farAway = marker('far-lake', 'Far Lake', 42.5, 20.43) // ≈ 13 km

describe('geo helpers', () => {
  it('measures straight-line distance', () => {
    expect(distanceMeters(bridge, tower)).toBeCloseTo(333.6, 0)
  })

  it('finds the nearest places within a radius, excluding the origin', () => {
    const result = nearest([bridge, tower, museum, farAway], bridge, { limit: 3, radius: 3000 })
    expect(result.map((r) => r.item.slug)).toEqual(['stone-tower', 'town-museum'])
  })

  it('computes bounds', () => {
    expect(boundsOf([bridge, farAway])).toEqual([
      [42.38, 20.43],
      [42.5, 20.43],
    ])
    expect(boundsOf([])).toBeNull()
  })
})

describe('basemap config', () => {
  it('defaults to OSM tiles for development, with attribution', () => {
    expect(basemapConfig({})).toEqual(OSM_DEVELOPMENT_TILES)
    expect(OSM_DEVELOPMENT_TILES.attribution).toContain('OpenStreetMap')
  })

  it('takes the production provider from the build environment', () => {
    const config = basemapConfig({
      VITE_MAP_TILE_URL: 'https://tiles.example.org/{z}/{x}/{y}.png',
      VITE_MAP_TILE_ATTRIBUTION: '© Example',
      VITE_MAP_MAX_ZOOM: '18',
    })
    expect(config).toEqual({
      url: 'https://tiles.example.org/{z}/{x}/{y}.png',
      attribution: '© Example',
      maxZoom: 18,
    })
    expect(basemapConfig({ VITE_MAP_MAX_ZOOM: '99' }).maxZoom).toBe(19)
  })
})

describe('Leaflet wrapper (real Leaflet in jsdom)', () => {
  it('draws accessible markers and reports clicks', async () => {
    const wrapper = mount(LeafletMap, {
      props: {
        markers: [bridge, { ...tower, kind: 'business' }],
        selected: 'stone-tower',
        user: null,
        label: 'Map',
        youAreHere: 'You',
      },
      attachTo: document.body,
    })
    await flushPromises()
    const pins = wrapper.findAll('.leaflet-marker-icon')
    expect(pins.map((p) => p.attributes('aria-label'))).toEqual(['Old Bridge', 'Stone Tower'])
    expect(pins.every((p) => p.attributes('role') === 'button' && p.attributes('tabindex') === '0')).toBe(
      true,
    )
    expect(wrapper.findAll('.map-pin.is-selected')).toHaveLength(1)
    expect(wrapper.findAll('.map-pin.is-business')).toHaveLength(1)
    expect(wrapper.find('.leaflet-control-attribution').text()).toContain('OpenStreetMap')
    await pins[0]!.trigger('click')
    expect(wrapper.emitted('select')).toEqual([['old-bridge']])
    wrapper.unmount()
  })
})

// --- the map page (Leaflet stubbed: the page's own behaviour is what is tested here) -----------------------------

async function render(path: string) {
  const pinia = createPinia()
  setActivePinia(pinia)
  const router = createRouter({ history: createMemoryHistory(), routes })
  installGuards(router)
  await router.push(path)
  const wrapper = mount(App, {
    global: {
      plugins: [pinia, router, i18n],
      stubs: {
        LeafletMap: {
          name: 'LeafletMap',
          props: ['markers', 'selected', 'user'],
          template: '<div data-test="map" />',
          methods: { invalidate() {}, fitAll() {} },
        },
      },
    },
    attachTo: document.body,
  })
  await flushPromises()
  return { wrapper, router }
}

const buttonByText = (wrapper: ReturnType<typeof mount>, text: string) =>
  wrapper.findAll('button').find((b) => b.text().trim() === text)!

beforeEach(() => {
  vi.clearAllMocks()
  setLocale('en')
  document.body.innerHTML = ''
  vi.mocked(publicApi.categories).mockResolvedValue([
    { slug: 'heritage', name: 'Heritage', icon: 'landmark', place_count: 3 },
    { slug: 'museums', name: 'Museums', icon: 'landmark', place_count: 0 },
  ])
  vi.mocked(publicApi.map).mockResolvedValue([bridge, tower, museum])
})
afterEach(() => vi.unstubAllGlobals())

describe('map page', () => {
  it('loads markers in the URL language and shows the count', async () => {
    const { wrapper } = await render('/en/map')
    expect(publicApi.map).toHaveBeenCalledWith('en', undefined)
    expect(wrapper.text()).toContain('3 places')
    expect(wrapper.findComponent({ name: 'LeafletMap' }).props('markers')).toHaveLength(3)
    expect(wrapper.find('.map-sheet').exists()).toBe(false) // nothing covers the map until asked
    await buttonByText(wrapper, 'Filters').trigger('click')
    expect(wrapper.text()).not.toContain('Museums') // categories without places are not offered
    expect(wrapper.text()).toContain('Heritage')
  })

  it('opens the preview card from a link and offers nearby places', async () => {
    const { wrapper, router } = await render('/en/map?place=old-bridge')
    const card = wrapper.get('article')
    expect(card.find('h2').text()).toBe('Old Bridge')
    expect(card.text()).toContain('Stone Tower')
    expect(card.text()).toContain('330 m away')
    expect(card.get('a').attributes('href')).toBe('/en/places/old-bridge')
    await wrapper
      .findAll('article button')
      .find((b) => b.text().startsWith('Stone Tower'))!
      .trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ place: 'stone-tower' })
    await wrapper.get('button[aria-label="Close"]').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({})
    expect(wrapper.find('article').exists()).toBe(false)
  })

  it('filters by category through the URL and drops a selection that is filtered out', async () => {
    const { wrapper, router } = await render('/en/map?place=town-museum')
    vi.mocked(publicApi.map).mockResolvedValue([bridge])
    await buttonByText(wrapper, 'Filters').trigger('click')
    await wrapper
      .findAll('button')
      .find((b) => b.text() === 'Heritage')!
      .trigger('click')
    await flushPromises()
    expect(publicApi.map).toHaveBeenLastCalledWith('en', 'heritage')
    expect(router.currentRoute.value.query).toEqual({ category: 'heritage' })
  })

  it('filters mixed markers to businesses and preserves list mode', async () => {
    const business = { ...tower, kind: 'business' as const }
    vi.mocked(publicApi.map).mockResolvedValueOnce([bridge, business])
    const { wrapper, router } = await render('/en/map?view=list&category=heritage&place=old-bridge')
    vi.mocked(publicApi.map).mockResolvedValueOnce([business])
    await buttonByText(wrapper, 'Local businesses').trigger('click')
    await flushPromises()
    expect(publicApi.map).toHaveBeenLastCalledWith('en', undefined, 'business')
    expect(publicApi.categories).toHaveBeenLastCalledWith('en', 'business')
    expect(router.currentRoute.value.query).toEqual({ kind: 'business', view: 'list' })
    expect(wrapper.text()).toContain('Local business')
    expect(wrapper.text()).toContain('Stone Tower')
    expect(wrapper.text()).not.toContain('Old Bridge')
  })

  it('offers the same places as a list, sorted by distance once the visitor shares their location', async () => {
    const getCurrentPosition = vi.fn((ok: PositionCallback) =>
      ok({ coords: { latitude: 42.39, longitude: 20.43 } } as GeolocationPosition),
    )
    vi.stubGlobal('navigator', { ...navigator, geolocation: { getCurrentPosition } })
    const { wrapper, router } = await render('/en/map')
    await buttonByText(wrapper, 'Show my location').trigger('click')
    await wrapper
      .findAll('button')
      .find((b) => b.text().includes('List'))!
      .trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ view: 'list' })
    const names = wrapper.findAll('section li a').map((a) => a.text())
    expect(names).toEqual(['Town Museum', 'Stone Tower', 'Old Bridge'])
    expect(wrapper.find('section').text()).toContain('from you')
    expect(wrapper.findComponent({ name: 'LeafletMap' }).props('user')).toEqual({
      latitude: 42.39,
      longitude: 20.43,
    })

    await wrapper.findAll('section li')[1]!.findAll('button').at(-1)!.trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ place: 'stone-tower' })
  })

  it('explains when location is not available', async () => {
    const getCurrentPosition = vi.fn((_ok: PositionCallback, fail?: PositionErrorCallback | null) =>
      fail?.({ code: 1 } as GeolocationPositionError),
    )
    vi.stubGlobal('navigator', { ...navigator, geolocation: { getCurrentPosition } })
    const { wrapper } = await render('/en/map')
    await buttonByText(wrapper, 'Show my location').trigger('click')
    expect(wrapper.get('[role="alert"]').text()).toContain('Your location is not available')
  })

  it('shows one panel at a time and closes it with Escape', async () => {
    const { wrapper, router } = await render('/en/map?place=old-bridge')
    expect(wrapper.findAll('.map-sheet')).toHaveLength(1)
    await buttonByText(wrapper, 'Filters').trigger('click')
    expect(wrapper.findAll('.map-sheet')).toHaveLength(1)
    expect(wrapper.find('article').exists()).toBe(false) // the place card gave way to the filters
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await flushPromises()
    expect(wrapper.get('article h2').text()).toBe('Old Bridge') // back to the place card
    window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({})
    expect(wrapper.find('.map-sheet').exists()).toBe(false)
  })

  it('finds places from the floating search', async () => {
    const { wrapper, router } = await render('/en/map')
    await wrapper.get('#map-search').setValue('tow')
    await buttonByText(wrapper, 'Stone TowerHeritage').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ place: 'stone-tower' })
  })

  it('never opens an empty guided tour', async () => {
    const { wrapper, router } = await render('/en/map')
    await buttonByText(wrapper, 'Discover Historic Gjakova').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({})
    expect(wrapper.find('.map-sheet').exists()).toBe(false)
    expect(document.body.textContent).toContain('Guided tours appear here once their stops are published.')
  })

  it('walks through published tour stops with progress', async () => {
    vi.mocked(publicApi.map).mockResolvedValue([
      bridge,
      marker('carshia-e-madhe', 'Grand Bazaar', 42.381, 20.43),
      marker('kulla-e-sahatit', 'Clock Tower', 42.382, 20.43),
    ])
    const { wrapper, router } = await render('/en/map')
    await buttonByText(wrapper, 'Discover Historic Gjakova').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ tour: 'historic-gjakova', place: 'carshia-e-madhe' })
    expect(wrapper.text()).toContain('Stop 1 of 2')
    expect(wrapper.get('[role="progressbar"]').attributes('aria-valuenow')).toBe('1')
    await buttonByText(wrapper, 'Next stop').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ tour: 'historic-gjakova', place: 'kulla-e-sahatit' })
    expect(wrapper.text()).toContain('Stop 2 of 2')
    // Choosing a place outside the tour leaves the tour.
    await wrapper.get('#map-search').setValue('old')
    await buttonByText(wrapper, 'Old BridgeHeritage').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ place: 'old-bridge' })
  })
})
