/** Physical walking navigation: real-location mode, next manoeuvre, off-route recalculation, arrival. */
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import App from '@/App.vue'
import { progressOn } from '@/composables/useWalkingNavigation'
import { reloadTourProgress } from '@/composables/useTourProgress'
import { i18n, setLocale } from '@/i18n'
import { installGuards, routes } from '@/router'
import { ApiError } from '@/services/http'
import { routesApi, type WalkingRoute } from '@/services/routesApi'
import { toursApi, type PublicTour } from '@/services/toursApi'

vi.mock('@/services/toursApi', async (original) => ({
  ...(await original<typeof import('@/services/toursApi')>()),
  toursApi: { list: vi.fn(), get: vi.fn() },
}))
vi.mock('@/services/routesApi', async (original) => ({
  ...(await original<typeof import('@/services/routesApi')>()),
  routesApi: { tour: vi.fn(), walking: vi.fn() },
}))

const CLOCK: [number, number] = [42.380511, 20.428147]
const CORNER: [number, number] = [42.3797, 20.4282]
const HADUM: [number, number] = [42.379204, 20.427291]

// An L-shaped route: south along Rruga A, then right (west) along Rruga B.
const route: WalkingRoute = {
  provider: 'osm-graph',
  attribution: '© OpenStreetMap contributors, ODbL 1.0',
  distance_m: 180,
  duration_min: 2.4,
  geometry: [CLOCK, CORNER, HADUM],
  segments: [
    {
      name: 'Rruga A',
      highway: 'pedestrian',
      distance_m: 90,
      steps: false,
      connector: false,
      start: 0,
      end: 1,
    },
    { name: 'Rruga B', highway: 'footway', distance_m: 90, steps: false, connector: false, start: 1, end: 2 },
  ],
  instructions: [
    { type: 'depart', modifier: null, street: 'Rruga A', distance_m: 90, index: 0 },
    { type: 'turn', modifier: 'right', street: 'Rruga B', distance_m: 90, index: 1 },
    { type: 'arrive', modifier: null, street: null, distance_m: 0, index: 2 },
  ],
  steps_avoided: false,
}

const place = (slug: string, name: string, at: [number, number]) => ({
  slug,
  name,
  short_description: name,
  latitude: at[0],
  longitude: at[1],
  thumbnail: null,
  has_heritage: false,
  is_demo: false,
})
const tour: PublicTour = {
  slug: 'city-tour',
  locale: 'en',
  title: 'City Tour',
  summary: '',
  description: null,
  min_minutes: 90,
  max_minutes: 90,
  stops: 2,
  available_stops: 2,
  published_at: null,
  stop_list: [1, 2].map((position) => ({
    position,
    name: position === 1 ? 'Hadum Mosque' : 'Museum',
    location: null,
    highlights: null,
    start_minute: null,
    planned_minutes: null,
    gap_before_minutes: 0,
    outside_city: false,
    place:
      position === 1 ? place('hadum', 'Hadum Mosque', HADUM) : place('museum', 'Museum', [42.3795, 20.4306]),
    pending_information: false,
  })),
}

let onFix: ((p: GeolocationPosition) => void) | null = null
let onError: ((e: GeolocationPositionError) => void) | null = null
const geolocation = {
  watchPosition: vi.fn((ok: typeof onFix, fail: typeof onError) => {
    onFix = ok
    onError = fail
    return 7
  }),
  clearWatch: vi.fn(),
}
function fix(at: [number, number], accuracy = 8) {
  onFix!({ coords: { latitude: at[0], longitude: at[1], accuracy } } as GeolocationPosition)
}

async function render() {
  setActivePinia(createPinia())
  const router = createRouter({ history: createMemoryHistory(), routes })
  installGuards(router)
  await router.push('/en/tours/city-tour/navigate')
  const wrapper = mount(App, { global: { plugins: [router, i18n] }, attachTo: document.body })
  await vi.waitFor(() => expect(wrapper.text()).toContain('Walking navigation'), { timeout: 5000 })
  await flushPromises()
  return wrapper
}
const button = (wrapper: ReturnType<typeof mount>, text: string) =>
  wrapper.findAll('button').find((b) => b.text().trim() === text)!

beforeEach(() => {
  vi.clearAllMocks()
  localStorage.clear()
  reloadTourProgress()
  setLocale('en')
  document.body.innerHTML = ''
  onFix = onError = null
  Object.defineProperty(navigator, 'geolocation', { value: geolocation, configurable: true })
  vi.mocked(toursApi.get).mockResolvedValue(tour)
  vi.mocked(routesApi.walking).mockResolvedValue(route)
})
afterEach(() => vi.useRealTimers())

describe('route progress', () => {
  it('finds the next manoeuvre and the distance left along the route', () => {
    const start = progressOn(route, CLOCK)
    expect(start.next?.type).toBe('turn')
    expect(start.offRoute).toBeLessThan(1)
    expect(Math.round(start.remaining)).toBeGreaterThan(150)
    const afterTurn = progressOn(route, [42.3795, 20.4277])
    expect(afterTurn.next?.type).toBe('arrive')
    expect(afterTurn.offRoute).toBeLessThan(15)
    const away = progressOn(route, [42.3812, 20.4295])
    expect(away.offRoute).toBeGreaterThan(100)
  })
})

describe('walking navigation page', () => {
  it('asks for location only on start, then guides, re-routes when the visitor leaves the route, and arrives', async () => {
    const wrapper = await render()
    expect(wrapper.find('h1').text()).toBe('To stop 1: Hadum Mosque')
    expect(wrapper.text()).toContain('The virtual tour on the map is separate')
    expect(geolocation.watchPosition).not.toHaveBeenCalled() // nothing before the visitor asks

    await button(wrapper, 'Use my location and start').trigger('click')
    expect(geolocation.watchPosition).toHaveBeenCalledOnce()
    expect(wrapper.text()).toContain('Finding your location')

    fix(CLOCK)
    await flushPromises()
    expect(routesApi.walking).toHaveBeenCalledWith(CLOCK, HADUM, false)
    expect(wrapper.find('[data-testid="nav-instruction"]').text()).toBe('Turn right onto Rruga B')
    expect(wrapper.text()).toMatch(/m left · about \d+ min/)

    // Two precise fixes far from the route: a new route from where the visitor is now.
    vi.useFakeTimers({ now: Date.now() + 11_000 })
    const away: [number, number] = [42.3812, 20.4295]
    fix(away)
    fix(away)
    await flushPromises()
    expect(routesApi.walking).toHaveBeenCalledTimes(2)
    expect(vi.mocked(routesApi.walking).mock.calls[1]![0]).toEqual(away)

    fix(HADUM)
    await flushPromises()
    expect(wrapper.text()).toContain('You have arrived at Hadum Mosque')
    await button(wrapper, 'Continue to stop 2').trigger('click')
    await flushPromises()
    expect(wrapper.find('h1').text()).toBe('To stop 2: Museum')
    expect(JSON.parse(localStorage.getItem('stacknova.tour-progress.v1')!)['city-tour'].position).toBe(2)
  })

  it('is honest outside the mapped area and when location is refused', async () => {
    vi.mocked(routesApi.walking).mockRejectedValue(
      new ApiError('route_unavailable', 'outside', 422, null, { reason: 'outside_coverage' }),
    )
    const wrapper = await render()
    await button(wrapper, 'Use my location and start').trigger('click')
    fix([42.3505, 20.4605])
    await flushPromises()
    expect(wrapper.text()).toContain('You are outside the mapped area of central Gjakova')
    expect(wrapper.find('[data-testid="nav-instruction"]').exists()).toBe(false)

    onError!({ code: 1, PERMISSION_DENIED: 1 } as GeolocationPositionError)
    await flushPromises()
    expect(wrapper.text()).toContain('Location access was not allowed')
    expect(geolocation.clearWatch).toHaveBeenCalledWith(7)
  })
})
