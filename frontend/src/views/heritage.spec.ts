/** Digital museum page, festival page, saved itinerary stops and the guided tour, with a real router. */
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import App from '@/App.vue'
import { reloadItinerary, useItinerary } from '@/composables/useItinerary'
import { i18n, setLocale } from '@/i18n'
import { HERITAGE_TOURS, tourStops } from '@/map/heritageTours'
import { installGuards, routes } from '@/router'
import { heritageApi, type Festival, type FestivalEvent, type StorySection } from '@/services/heritageApi'
import { publicApi } from '@/services/publicApi'
import type { PlaceDetail } from '@/types/api'

vi.mock('@/services/publicApi', () => ({ publicApi: { place: vi.fn() } }))
vi.mock('@/services/heritageApi', async (original) => ({
  ...(await original<typeof import('@/services/heritageApi')>()),
  heritageApi: { place: vi.fn(), festival: vi.fn(), festivals: vi.fn(), importDrafts: vi.fn() },
}))
// Leaflet needs a real layout engine; the map itself is covered by map.spec and browser checks.
vi.mock('@/components/map/LeafletMap.vue', () => ({
  __esModule: true,
  default: { template: '<div data-test="map" />' },
}))

const museum = (extra: Partial<PlaceDetail> = {}): PlaceDetail => ({
  slug: 'muzeu-etnografik-gjakove',
  locale: 'en',
  name: 'Ethnographic Museum',
  short_description: 'A traditional house museum.',
  category: { slug: 'museums', name: 'Museums' },
  latitude: 42.381,
  longitude: 20.43,
  visit_duration_minutes: 60,
  is_free: false,
  admission_fee: null,
  currency: 'EUR',
  wheelchair_access: 'unknown',
  is_demo: false,
  image: null,
  has_model_3d: false,
  description: null,
  history: null,
  address: null,
  price_notes: null,
  accessibility_notes: null,
  phone: null,
  email: null,
  website: null,
  opening_hours: { mode: 'unknown', timezone: 'Europe/Belgrade', weekly: [], exceptions: [], notes: null },
  images: [],
  model_3d: null,
  nearby: [
    {
      slug: 'carshia-e-madhe',
      name: 'Grand Bazaar',
      category: { slug: 'heritage', name: 'Heritage' },
      distance_meters: 300,
      image: null,
    },
  ],
  has_heritage: true,
  verified_at: null,
  updated_at: '2026-11-23T10:00:00Z',
  ...extra,
})

const section = (key: StorySection['section'], extra: Partial<StorySection> = {}): StorySection => ({
  section: key,
  locale: 'en',
  title: `${key} title`,
  body: `${key} body`,
  highlights: [],
  source_label: 'Museum catalogue 2024',
  source_url: null,
  source_pages: 'p. 1',
  approved_at: '2026-11-23T10:00:00Z',
  ...extra,
})

async function render(path: string) {
  setActivePinia(createPinia())
  const router = createRouter({ history: createMemoryHistory(), routes })
  installGuards(router)
  await router.push(path)
  const wrapper = mount(App, { global: { plugins: [router, i18n] }, attachTo: document.body })
  await flushPromises()
  await flushPromises()
  return { wrapper, router }
}

beforeEach(() => {
  vi.clearAllMocks()
  localStorage.clear()
  reloadItinerary()
  setLocale('en')
  document.body.innerHTML = ''
})

describe('digital museum page', () => {
  it('shows approved sections only, bilingual names and browseable collections', async () => {
    vi.mocked(publicApi.place).mockImplementation(async (lang) =>
      lang === 'sq' ? museum({ name: 'Muzeu Etnografik' }) : museum(),
    )
    vi.mocked(heritageApi.place).mockResolvedValue({
      place_slug: 'muzeu-etnografik-gjakove',
      sections: [
        section('history', {
          highlights: [{ title: '9 October 1951', detail: 'Founded.', pages: 'pp. 16–17' }],
        }),
        section('artifacts', {
          title: 'Historical artifacts',
          highlights: [
            { title: 'Çifteli', detail: 'String instrument', pages: 'p. 115' },
            { title: 'Sharki', detail: 'String instrument', pages: 'p. 115' },
          ],
        }),
        section('textiles', { title: 'Clothing and textiles', locale: 'sq' }),
      ],
    })
    const { wrapper } = await render('/en/places/muzeu-etnografik-gjakove/heritage')
    expect(wrapper.find('h1').text()).toBe('Ethnographic Museum')
    expect(wrapper.text()).toContain('Muzeu Etnografik')
    expect(wrapper.text()).toContain('9 October 1951')
    expect(wrapper.text()).toContain('Source: Museum catalogue 2024, p. 1')
    // Empty sections are left out; no stock hero image; no 3D section without a real model.
    expect(wrapper.text()).not.toContain('architecture title')
    expect(wrapper.find('#story-exhibitions').exists()).toBe(false)
    expect(wrapper.find('header img').exists()).toBe(false)
    expect(wrapper.find('#story-3d').exists()).toBe(false)

    const tabs = wrapper.findAll('[role="tab"]')
    expect(tabs.map((t) => t.text())).toEqual(['Historical artifacts', 'Clothing and textiles'])
    expect(wrapper.get('[role="tabpanel"]').text()).toContain('Çifteli')
    await wrapper.get('button[aria-label="Next object"]').trigger('click')
    expect(wrapper.get('[role="tabpanel"]').text()).toContain('Object 2 of 2')
    expect(wrapper.get('[role="tabpanel"]').text()).toContain('Sharki')
    await tabs[1]!.trigger('click')
    expect(wrapper.get('[role="tabpanel"]').text()).toContain('Shown in Albanian')

    const save = wrapper.findAll('button[aria-pressed]').find((b) => b.text() === 'Add to itinerary')!
    await save.trigger('click')
    expect(save.text()).toBe('In your itinerary')
    expect(JSON.parse(localStorage.getItem('stacknova.itinerary.v1')!)).toEqual([
      { kind: 'place', slug: 'muzeu-etnografik-gjakove', name: 'Ethnographic Museum' },
    ])
  })

  it('never shows the development placeholder as the museum model', async () => {
    vi.mocked(publicApi.place).mockResolvedValue(
      museum({
        model_3d: {
          url: '/media/x/model.glb',
          size_bytes: 48000,
          alt: 'Bridge',
          caption: null,
          credit: null,
          is_placeholder: true,
        },
      }),
    )
    vi.mocked(heritageApi.place).mockResolvedValue({ place_slug: 'x', sections: [section('history')] })
    const { wrapper } = await render('/en/places/muzeu-etnografik-gjakove/heritage')
    expect(wrapper.find('#story-3d').exists()).toBe(false)
  })

  it('explains when no story has been approved yet', async () => {
    vi.mocked(publicApi.place).mockResolvedValue(museum({ has_heritage: false }))
    vi.mocked(heritageApi.place).mockResolvedValue({ place_slug: 'x', sections: [] })
    const { wrapper } = await render('/en/places/muzeu-etnografik-gjakove/heritage')
    expect(wrapper.text()).toContain('has not been approved for publication yet')
    expect(wrapper.find('[role="tablist"]').exists()).toBe(false)
  })
})

describe('festival page', () => {
  const event = (slug: string, timing: FestivalEvent['timing'], extra: Partial<FestivalEvent> = {}) =>
    ({
      slug,
      title: `Title ${slug}`,
      summary: 'Summary',
      description: 'Description',
      accessibility_notes: null,
      category: 'concert',
      start_at: timing === 'past' ? '2024-11-10T18:00:00Z' : '2026-11-28T18:00:00Z',
      end_at: timing === 'past' ? '2024-11-10T20:00:00Z' : '2026-11-28T20:00:00Z',
      timezone: 'Europe/Belgrade',
      venue: 'Palace of Culture',
      place_slug: null,
      parent_slug: null,
      latitude: 42.38,
      longitude: 20.43,
      organizer: 'Organiser',
      contact: null,
      accessibility: 'unknown',
      free: true,
      price: null,
      attendance: 'fixed',
      visit_minutes: null,
      windows: [],
      is_demo: false,
      images: [],
      series: 'ditet-e-nentorit',
      timing,
      ...extra,
    }) as FestivalEvent
  const festival = (events: FestivalEvent[]): Festival => ({
    series: 'ditet-e-nentorit',
    overview: {
      locale: 'en',
      title: 'Ditët e Nëntorit (November Days)',
      body: 'A cultural festival.',
      highlights: [{ title: 'First edition', detail: 'November 2024', pages: null }],
      source_label: 'Organiser page',
      source_url: 'https://example.org/festival',
      approved_at: null,
    },
    events,
  })

  it('separates upcoming and past sessions and only saves attendable ones', async () => {
    vi.mocked(heritageApi.festival).mockResolvedValue(
      festival([event('old', 'past'), event('soon', 'upcoming', { category: 'exhibition' })]),
    )
    const { wrapper } = await render('/en/festivals/ditet-e-nentorit')
    expect(wrapper.find('h1').text()).toBe('Ditët e Nëntorit (November Days)')
    expect(wrapper.text()).toContain('1 programme item you can still attend')
    expect(wrapper.text()).toContain('First edition')
    const cards = wrapper
      .findAll('#f-programme ~ * li, section li')
      .filter((li) => li.text().includes('Title'))
    expect(cards.length).toBe(2)
    expect(wrapper.text()).toContain('Past')
    expect(wrapper.findAll('button').filter((b) => b.text() === 'Add to itinerary').length).toBe(1)

    await wrapper
      .findAll('button')
      .find((b) => b.text().startsWith('Past'))!
      .trigger('click')
    expect(wrapper.text()).not.toContain('Title soon')
    expect(wrapper.text()).toContain('Title old')
  })

  it('says so when no programme is published', async () => {
    vi.mocked(heritageApi.festival).mockResolvedValue(festival([]))
    const { wrapper } = await render('/en/festivals/ditet-e-nentorit')
    expect(wrapper.text()).toContain('has not published a dated programme yet')
    expect(wrapper.text()).toContain('No upcoming programme has been published')
  })
})

describe('itinerary and guided tour', () => {
  it('keeps at most 8 stops of a kind and ignores tampered storage', () => {
    localStorage.setItem('stacknova.itinerary.v1', '[{"kind":"place","slug":"BAD SLUG","name":"x"}, 5]')
    reloadItinerary()
    const itinerary = useItinerary()
    expect(itinerary.stops.value).toEqual([])
    for (let i = 0; i < 8; i++)
      expect(itinerary.add({ kind: 'place', slug: `p-${i}`, name: `P${i}` })).toBe(true)
    expect(itinerary.add({ kind: 'place', slug: 'p-9', name: 'P9' })).toBe(false)
    expect(itinerary.add({ kind: 'event', slug: 'e-1', name: 'E1' })).toBe(true)
    expect(itinerary.places.value).toHaveLength(8)
    expect(itinerary.events.value).toEqual(['e-1'])
    itinerary.remove('place', 'p-0')
    expect(itinerary.has('place', 'p-0')).toBe(false)
    itinerary.clear()
  })

  it('shows only published stops, in the curated order', () => {
    const tour = HERITAGE_TOURS[0]!
    const published = [
      { slug: 'kulla-e-sahatit', name: 'Clock Tower' },
      { slug: 'unrelated', name: 'Other' },
      { slug: 'carshia-e-madhe', name: 'Grand Bazaar' },
    ]
    expect(tourStops(tour, published).map((s) => s.slug)).toEqual(['carshia-e-madhe', 'kulla-e-sahatit'])
  })
})
