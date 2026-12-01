/** Official guided tours: itinerary with the official schedule, actions and progress, with a real router. */
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import App from '@/App.vue'
import { reloadItinerary } from '@/composables/useItinerary'
import { reloadTourProgress } from '@/composables/useTourProgress'
import { i18n, setLocale } from '@/i18n'
import { installGuards, routes } from '@/router'
import { routesApi, type TourRoute, type WalkingRoute } from '@/services/routesApi'
import { toursApi, type PublicStop, type PublicTour } from '@/services/toursApi'

vi.mock('@/services/toursApi', async (original) => ({
  ...(await original<typeof import('@/services/toursApi')>()),
  toursApi: { list: vi.fn(), get: vi.fn() },
}))
vi.mock('@/services/routesApi', async (original) => ({
  ...(await original<typeof import('@/services/routesApi')>()),
  routesApi: { tour: vi.fn(), walking: vi.fn() },
}))

const leg: WalkingRoute = {
  provider: 'osm-graph',
  attribution: '© OpenStreetMap contributors, ODbL 1.0',
  distance_m: 412,
  duration_min: 5.6,
  geometry: [
    [42.3805, 20.4281],
    [42.3797, 20.4306],
  ],
  segments: [],
  instructions: [],
  steps_avoided: false,
}
const tourRoute: TourRoute = {
  slug: 'city-tour',
  legs: [{ from_position: 1, to_position: 3, route: leg, unavailable: null }],
  distance_m: 412,
  duration_min: 5.6,
  complete: false,
}

const stop = (position: number, extra: Partial<PublicStop> = {}): PublicStop => ({
  position,
  name: `Stop ${position}`,
  location: null,
  highlights: `Highlights ${position}`,
  start_minute: null,
  planned_minutes: null,
  gap_before_minutes: 0,
  outside_city: false,
  place: null,
  pending_information: true,
  ...extra,
})
const place = (slug: string, name: string, heritage = false) => ({
  slug,
  name,
  short_description: name,
  latitude: 42.38,
  longitude: 20.43,
  thumbnail: null,
  has_heritage: heritage,
  is_demo: false,
})
const tour: PublicTour = {
  slug: 'city-tour',
  locale: 'en',
  title: 'City Tour: Discover the Heart of Gjakova',
  summary: 'A walk through the bazaar.',
  description: null,
  min_minutes: 90,
  max_minutes: 120,
  stops: 3,
  available_stops: 2,
  published_at: null,
  stop_list: [
    stop(1, {
      start_minute: 0,
      planned_minutes: 15,
      place: place('kulla-e-sahatit', 'Clock Tower'),
      pending_information: false,
    }),
    stop(2, { name: 'Loma e Drithit', start_minute: 15, planned_minutes: 10 }),
    stop(3, {
      name: 'Ethnographic Museum',
      start_minute: 30,
      planned_minutes: null,
      gap_before_minutes: 5,
      place: place('muzeu-etnografik-gjakove', 'Ethnographic Museum', true),
      pending_information: false,
    }),
  ],
}

async function render(path: string) {
  setActivePinia(createPinia())
  const router = createRouter({ history: createMemoryHistory(), routes })
  installGuards(router)
  await router.push(path)
  const wrapper = mount(App, { global: { plugins: [router, i18n] }, attachTo: document.body })
  await flushPromises()
  return { wrapper, router }
}
const button = (wrapper: ReturnType<typeof mount>, text: string) =>
  wrapper.findAll('button').find((b) => b.text().trim() === text)!

beforeEach(() => {
  vi.clearAllMocks()
  localStorage.clear()
  reloadItinerary()
  reloadTourProgress()
  setLocale('en')
  document.body.innerHTML = ''
  vi.mocked(toursApi.get).mockResolvedValue(tour)
  vi.mocked(toursApi.list).mockResolvedValue([])
  vi.mocked(routesApi.tour).mockResolvedValue(tourRoute)
})

describe('guided tour page', () => {
  it('shows the official schedule, the transition gap and stops still being completed', async () => {
    const { wrapper } = await render('/en/tours/city-tour')
    expect(wrapper.find('h1').text()).toBe('City Tour: Discover the Heart of Gjakova')
    const text = wrapper.text()
    expect(text).toContain('90–120 min')
    expect(text).toContain('0:00 – 0:15')
    expect(text).toContain('5 min to move on to the next stop')
    expect(text).toContain('final visit')
    expect(text).toContain('still completing the information')
    // Only stops with a verified place link to more information; the museum opens its heritage story.
    const links = wrapper.findAll('a').filter((a) => a.text().includes('View historical information'))
    expect(links.map((a) => a.attributes('href'))).toEqual([
      '/en/places/kulla-e-sahatit',
      '/en/places/muzeu-etnografik-gjakove/heritage',
    ])
    // Walking legs follow mapped streets; a tour with gaps says so.
    expect(text).toContain('Walk 410 m · about 6 min along mapped streets')
    expect(text).toContain('Some parts of this tour have no mapped walking route yet.')
    expect(text).toContain('© OpenStreetMap contributors')
    // Physical navigation is its own page, separate from the virtual tour.
    const nav = wrapper.findAll('a').find((a) => a.text().includes('Start walking navigation'))!
    expect(nav.attributes('href')).toBe('/en/tours/city-tour/navigate')
  })

  it('says honestly when a leg has no mapped walking route', async () => {
    vi.mocked(routesApi.tour).mockResolvedValue({
      ...tourRoute,
      legs: [{ from_position: 1, to_position: 3, route: null, unavailable: 'outside_coverage' }],
      distance_m: 0,
      duration_min: 0,
    })
    const { wrapper } = await render('/en/tours/city-tour')
    expect(wrapper.text()).toContain('No mapped walking route for this part')
    expect(wrapper.text()).not.toContain('along mapped streets')
  })

  it('adds only verified stops to the itinerary and tracks progress across visits', async () => {
    const { wrapper } = await render('/en/tours/city-tour')
    await button(wrapper, 'Add tour to my itinerary').trigger('click')
    expect(
      JSON.parse(localStorage.getItem('stacknova.itinerary.v1')!).map((s: { slug: string }) => s.slug),
    ).toEqual(['kulla-e-sahatit', 'muzeu-etnografik-gjakove'])
    expect(wrapper.text()).toContain('Stop 1 of 3')
    await button(wrapper, 'Next stop').trigger('click')
    expect(wrapper.text()).toContain('Stop 2 of 3')
    await button(wrapper, 'Pause').trigger('click')
    expect(wrapper.text()).toContain('Paused')
    expect(button(wrapper, 'Next stop').attributes('disabled')).toBeDefined()
    await button(wrapper, 'Resume').trigger('click')
    await button(wrapper, 'Next stop').trigger('click')
    await button(wrapper, 'Complete tour').trigger('click')
    expect(wrapper.text()).toContain('Tour completed')
    expect(JSON.parse(localStorage.getItem('stacknova.tour-progress.v1')!)['city-tour']).toMatchObject({
      position: 3,
      completed: true,
    })
    await button(wrapper, 'Start again').trigger('click')
    expect(wrapper.text()).toContain('Stop 1 of 3')
  })

  it('starts the virtual tour on the map at the next stop that has a place', async () => {
    const { wrapper, router } = await render('/en/tours/city-tour')
    await button(wrapper, 'Next stop').trigger('click') // stop 2 has no place yet
    await button(wrapper, 'Continue virtual tour').trigger('click') // progress started: the label says so
    // The map is a lazily loaded route: wait for the navigation to finish.
    await vi.waitFor(() => expect(router.currentRoute.value.name).toBe('map'), { timeout: 5000 })
    expect(router.currentRoute.value.query).toMatchObject({
      tour: 'city-tour',
      place: 'muzeu-etnografik-gjakove',
    })
  })

  it('lists tours with an honest empty state', async () => {
    const { wrapper } = await render('/en/tours')
    expect(wrapper.text()).toContain('No guided tour has been published yet')
  })
})
