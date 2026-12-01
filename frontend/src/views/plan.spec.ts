/** Planner page and its pure helpers, with a real router and a mocked API. */
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import App from '@/App.vue'
import { i18n, setLocale } from '@/i18n'
import { installGuards, routes } from '@/router'
import { adminApi } from '@/services/adminApi'
import { ApiError } from '@/services/http'
import { publicApi } from '@/services/publicApi'
import type { PlanOut } from '@/types/api'
import { clock, defaultForm, formFromQuery, localToInstant, queryFromForm, toRequest } from '@/utils/plan'

vi.mock('@/services/publicApi', () => ({
  publicApi: {
    categories: vi.fn(),
    places: vi.fn(),
    map: vi.fn(),
    plan: vi.fn(),
    features: vi.fn(),
    planNarrative: vi.fn(),
  },
}))
vi.mock('@/services/adminApi', () => ({
  adminApi: { login: vi.fn(), me: vi.fn(), logout: vi.fn(), changePassword: vi.fn() },
}))

const place = (slug: string, name: string, is_demo = false) => ({
  slug,
  name,
  category: 'Heritage',
  latitude: 42.38,
  longitude: 20.43,
  thumbnail: null,
  is_demo,
})

const plan: PlanOut = {
  locale: 'en',
  start_at: '2026-11-16T08:55:00Z', // 09:55 in Gjakova
  end_at: '2026-11-16T11:10:00Z',
  budget_minutes: 180,
  used_minutes: 135,
  unused_minutes: 45,
  stops: [
    {
      order: 1,
      place: place('old-bridge', 'Old Bridge', true),
      travel: { minutes: 8, meters: 604, estimated: true },
      arrive_at: '2026-11-16T09:03:00Z',
      wait_minutes: 0,
      visit_start_at: '2026-11-16T09:03:00Z',
      depart_at: '2026-11-16T09:33:00Z',
      visit_minutes: 30,
      closes_at: '2026-11-16T23:00:00Z', // midnight: always open, no "closes at" line
    },
    {
      order: 2,
      place: place('museum', 'Museum'),
      travel: { minutes: 12, meters: 900, estimated: false },
      arrive_at: '2026-11-16T09:45:00Z',
      wait_minutes: 15,
      visit_start_at: '2026-11-16T10:00:00Z',
      depart_at: '2026-11-16T11:10:00Z',
      visit_minutes: 70,
      closes_at: '2026-11-16T16:00:00Z',
    },
  ],
  excluded: [{ slug: 'mosque', name: 'Mosque', reason: 'hours_unknown' }],
  warnings: ['estimated_travel', 'demo_content'],
  assumptions: {
    timezone: 'Europe/Belgrade',
    pace: 'normal',
    visit_time_factor: 1,
    walking_meters_per_minute: 75,
    detour_factor: 1.3,
    start_label: 'centre',
    start_latitude: 42.3803,
    start_longitude: 20.4308,
  },
}

async function render(path: string) {
  const pinia = createPinia()
  setActivePinia(pinia)
  const router = createRouter({ history: createMemoryHistory(), routes })
  installGuards(router)
  await router.push(path)
  const wrapper = mount(App, { global: { plugins: [pinia, router, i18n] }, attachTo: document.body })
  await flushPromises()
  return { wrapper, router }
}

beforeEach(() => {
  vi.clearAllMocks()
  localStorage.clear()
  setLocale('en')
  document.body.innerHTML = ''
  vi.mocked(adminApi.me).mockRejectedValue(new ApiError('not_authenticated', 'x', 401))
  vi.mocked(publicApi.categories).mockResolvedValue([
    { slug: 'heritage', name: 'Heritage', icon: 'landmark', place_count: 3 },
    { slug: 'food-and-drink', name: 'Food and drink', icon: 'utensils', place_count: 0 },
  ])
  vi.mocked(publicApi.map).mockResolvedValue([])
  vi.mocked(publicApi.plan).mockResolvedValue(plan)
  vi.mocked(publicApi.features).mockResolvedValue({ ai: false })
})

describe('plan helpers', () => {
  it('round-trips the form through the URL and ignores junk', () => {
    const form = {
      ...defaultForm(),
      minutes: 180,
      categories: ['museums', 'heritage'],
      pace: 'quick' as const,
    }
    form.start = 'place'
    form.startPlace = 'old-bridge'
    form.when = 'later'
    form.at = '2026-11-16T10:00'
    form.wheelchair = true
    const query = queryFromForm(form)
    expect(query).toEqual({
      minutes: '180',
      interests: 'heritage,museums',
      start: 'place',
      from: 'old-bridge',
      at: '2026-11-16T10:00',
      pace: 'quick',
      wheelchair: '1',
    })
    expect(formFromQuery(query)).toEqual({ ...form, categories: ['heritage', 'museums'] })
    expect(queryFromForm(defaultForm())).toEqual({ minutes: '120' })
    expect(
      formFromQuery({ minutes: '9999', interests: 'ok,<script>', pace: 'sprint', at: 'tomorrow' }),
    ).toEqual({
      ...defaultForm(),
      categories: ['ok'],
    })
  })

  it('never writes the visitor location to the URL', () => {
    const form = { ...defaultForm(), start: 'location' as const }
    expect(queryFromForm(form)).toEqual({ minutes: '120', start: 'location' })
    expect(toRequest(form, { latitude: 42.39, longitude: 20.44 }).start).toEqual({
      type: 'location',
      latitude: 42.39,
      longitude: 20.44,
    })
    expect(toRequest(form, null).start).toEqual({ type: 'centre' }) // location refused: centre
  })

  it('converts Gjakova local time to an instant, including on daylight-saving days', () => {
    expect(localToInstant('2026-11-16T10:00')).toBe('2026-11-16T09:00:00.000Z') // winter, UTC+1
    expect(localToInstant('2026-07-01T10:00')).toBe('2026-07-01T08:00:00.000Z') // summer, UTC+2
    expect(localToInstant('2026-03-29T12:00')).toBe('2026-03-29T10:00:00.000Z') // after the spring change
    expect(localToInstant('2026-10-25T12:00')).toBe('2026-10-25T11:00:00.000Z') // after the autumn change
    expect(clock('2026-11-16T09:00:00Z', 'en', 'Europe/Belgrade')).toBe('10:00')
    expect(() => localToInstant('2027-03-28T02:30')).toThrow()
    expect(() => localToInstant('2027-10-31T02:30')).toThrow()
    expect(localToInstant('2027-10-31T02:30', 'Europe/Belgrade', 'earlier')).toBe('2027-10-31T00:30:00.000Z')
    expect(localToInstant('2027-10-31T02:30', 'Europe/Belgrade', 'later')).toBe('2027-10-31T01:30:00.000Z')
  })
})

describe('plan page', () => {
  it('keeps a single request in flight and indicates loading', async () => {
    let finish!: (output: PlanOut) => void
    vi.mocked(publicApi.plan).mockReturnValueOnce(
      new Promise((resolve) => {
        finish = resolve
      }),
    )
    const { wrapper } = await render('/en/plan')
    await wrapper.get('form').trigger('submit')
    await wrapper.get('form').trigger('submit')
    expect(publicApi.plan).toHaveBeenCalledTimes(1)
    expect(wrapper.get('form button[type=submit]').attributes('aria-busy')).toBe('true')
    finish(plan)
    await flushPromises()
    expect(wrapper.get('form button[type=submit]').attributes('aria-busy')).toBeUndefined()
    expect(wrapper.findAll('ol > li')).toHaveLength(2)
  })

  it('opts into event categories, renders typed stops, and keeps AI narration off', async () => {
    vi.mocked(publicApi.features).mockResolvedValue({ ai: true })
    vi.mocked(publicApi.plan).mockResolvedValue({
      ...plan,
      include_events: true,
      stops: [
        ...plan.stops.slice(0, 1),
        {
          order: 2,
          type: 'event',
          id: 'event:workshop',
          travel: { minutes: 12, meters: 800, estimated: false },
          arrive_at: '2026-11-16T09:45:00Z',
          wait_minutes: 15,
          visit_start_at: '2026-11-16T10:00:00Z',
          depart_at: '2026-11-16T11:10:00Z',
          visit_minutes: 70,
          closes_at: '2026-11-16T11:10:00Z',
          event: {
            slug: 'workshop',
            title: 'Market rehearsal',
            category: 'market',
            venue: 'Public hall',
            latitude: 42.38,
            longitude: 20.43,
            start_at: '2026-11-16T10:00:00Z',
            end_at: '2026-11-16T11:10:00Z',
            attendance: 'fixed',
            timezone: 'Europe/Belgrade',
            detail_url: '/en/events/workshop',
            is_demo: false,
          },
        },
      ],
      excluded: [{ type: 'event', id: 'event:tour', slug: 'tour', name: 'Tour', reason: 'late_arrival' }],
    })
    const { wrapper, router } = await render('/en/plan')
    const include = wrapper.findAll('label').find((label) => label.text() === 'Include local events')!
    await include.get('input').setValue(true)
    await wrapper.get('input[value="market"]').setValue(true)
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(publicApi.plan).toHaveBeenCalledWith(
      'en',
      expect.objectContaining({
        include_events: true,
        event_categories: ['market'],
      }),
    )
    expect(router.currentRoute.value.query).toMatchObject({ events: '1', event_categories: 'market' })
    expect(wrapper.get('ol a[href="/en/places/old-bridge"]').text()).toBe('Old Bridge')
    expect(wrapper.get('ol a[href="/en/events/workshop"]').text()).toBe('Market rehearsal')
    expect(wrapper.text()).toContain('Wait 15 min until 11:00')
    expect(wrapper.text()).toContain('Attend for 1 h 10 min')
    expect(wrapper.text()).toContain('You cannot arrive before the scheduled start.')
    expect(wrapper.text()).not.toContain('Describe my walk')
  })

  it('shows the empty event state and selected categories on an Albanian shared plan', async () => {
    vi.mocked(publicApi.plan).mockResolvedValue({
      ...plan,
      include_events: true,
      stops: [],
      excluded: [],
      warnings: ['no_stops'],
    })
    const { wrapper } = await render('/sq/plan?minutes=60&events=1&event_categories=market,invalid,market')
    expect(wrapper.text()).toContain('Përfshi ngjarjet lokale')
    expect(wrapper.text()).toContain('Nuk ka ngjarje të përshtatshme të planifikuara gjatë kësaj vizite.')
    expect(wrapper.get<HTMLInputElement>('input[value="market"]').element.checked).toBe(true)
    expect(publicApi.plan).toHaveBeenCalledWith(
      'sq',
      expect.objectContaining({ event_categories: ['market'] }),
    )
  })

  it('sends the form, shows a numbered timeline, exclusions and warnings, and puts settings in the URL', async () => {
    const { wrapper, router } = await render('/en/plan')
    expect(wrapper.text()).toContain('Your plan will appear here.')
    expect(wrapper.text()).toContain('Heritage')
    expect(wrapper.text()).not.toContain('Food and drink') // no places in it

    await wrapper.get('input[name="minutes"][value="180"]').setValue(true)
    await wrapper.findAll('input[type="checkbox"]')[0]!.setValue(true) // Heritage
    await wrapper.get('form').trigger('submit')
    await flushPromises()

    expect(publicApi.plan).toHaveBeenCalledWith('en', {
      minutes: 180,
      categories: ['heritage'],
      start: { type: 'centre' },
      start_at: null,
      pace: 'normal',
      mode: 'walking',
      wheelchair: false,
    })
    expect(router.currentRoute.value.query).toEqual({ minutes: '180', interests: 'heritage' })

    const text = wrapper.text()
    expect(text).toContain('2 stops, 2 h 15 min in total')
    expect(text).toContain('From 09:55 to 12:10.')
    expect(text).toContain('45 min to spare.')
    const items = wrapper.findAll('ol > li')
    expect(items).toHaveLength(2)
    expect(items[0]!.text()).toContain('Walk about 8 min (about 600 m, estimated)')
    expect(items[0]!.text()).toContain('10:03–10:33')
    expect(items[0]!.text()).toContain('Demo data')
    expect(items[0]!.text()).not.toContain('Closes at')
    expect(items[1]!.text()).toContain('Walk 12 min (900 m)')
    expect(items[1]!.text()).toContain('Opens at 11:00: wait 15 min')
    expect(items[1]!.text()).toContain('Closes at 17:00')
    expect(items[1]!.get('a[href="/en/places/museum"]').text()).toBe('Museum')
    expect(text).toContain('Not in this plan')
    expect(text).toContain('Opening hours not known')
    expect(text).toContain('based on straight-line distance')
  })

  it('runs a shared link straight away, with the chosen time converted to an instant', async () => {
    const { wrapper } = await render('/sq/plan?minutes=240&at=2026-11-16T10:00&pace=relaxed&wheelchair=1')
    expect(publicApi.plan).toHaveBeenCalledWith('sq', {
      minutes: 240,
      categories: [],
      start: { type: 'centre' },
      start_at: '2026-11-16T09:00:00.000Z',
      pace: 'relaxed',
      mode: 'walking',
      wheelchair: true,
    })
    expect(wrapper.find('h1').text()).toBe('Planifikoni vizitën')
    expect(wrapper.text()).toContain('2 ndalesa')
  })

  it('explains when nothing fits and when the request fails', async () => {
    vi.mocked(publicApi.plan).mockResolvedValueOnce({ ...plan, stops: [], warnings: ['no_stops'] })
    const { wrapper } = await render('/en/plan?minutes=60')
    expect(wrapper.text()).toContain('Nothing fits this time')
    expect(wrapper.text()).not.toContain('No stops fit.') // the heading already says it

    vi.mocked(publicApi.plan).mockRejectedValueOnce(new ApiError('internal_error', 'x', 500, 'req-1'))
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(wrapper.get('[role="alert"]').text()).toContain('The server could not complete the request.')
  })

  it('falls back to the town centre when location is refused', async () => {
    Object.defineProperty(navigator, 'geolocation', {
      configurable: true,
      value: { getCurrentPosition: (_ok: unknown, fail: () => void) => fail() },
    })
    const { wrapper, router } = await render('/en/plan?minutes=120&start=location')
    expect(vi.mocked(publicApi.plan).mock.calls[0]![1].start).toEqual({ type: 'centre' })
    expect(wrapper.text()).toContain('could not get your location')
    expect(JSON.stringify(router.currentRoute.value.query)).not.toMatch(/lat|lon|42\./)
  })
})

describe('plan description (AI)', () => {
  const narrative = {
    intro: 'A gentle walk with two stops.',
    stops: [
      { slug: 'old-bridge', text: 'Start on the old stone bridge.' },
      { slug: 'museum', text: 'Then spend an hour in the museum.' },
    ],
    closing: 'Enjoy the rest of the day.',
  }

  it('offers the button only when AI is available, and keeps the plan unchanged', async () => {
    vi.mocked(publicApi.features).mockResolvedValue({ ai: true })
    vi.mocked(publicApi.planNarrative).mockResolvedValue({ plan, narrative, notice: null })
    const { wrapper } = await render('/en/plan?minutes=180')
    const button = wrapper.findAll('button').find((b) => b.text() === 'Describe my walk')!
    await button.trigger('click')
    await flushPromises()

    // Same request as the plan on screen, with its exact start time so the server recomputes the same plan.
    expect(vi.mocked(publicApi.planNarrative).mock.calls[0]).toEqual([
      'en',
      { ...vi.mocked(publicApi.plan).mock.calls[0]![1], start_at: plan.start_at },
    ])
    const text = wrapper.text()
    expect(text).toContain('A gentle walk with two stops.')
    expect(text).toContain('checked against them')
    const items = wrapper.findAll('ol > li')
    expect(items[0]!.text()).toContain('Start on the old stone bridge.')
    expect(items[1]!.text()).toContain('Then spend an hour in the museum.')
    expect(items[1]!.text()).toContain('11:00–12:10') // the plan's own times are untouched
    expect(text).toContain('Enjoy the rest of the day.')
    expect(wrapper.findAll('button').some((b) => b.text() === 'Describe my walk')).toBe(false)
  })

  it('ignores a description that belongs to a different plan, and explains failures', async () => {
    vi.mocked(publicApi.features).mockResolvedValue({ ai: true })
    const otherPlan = { ...plan, stops: plan.stops.slice(1) }
    vi.mocked(publicApi.planNarrative)
      .mockResolvedValueOnce({ plan: otherPlan, narrative, notice: null })
      .mockResolvedValueOnce({ plan, narrative: null, notice: 'unverified' })
      .mockRejectedValueOnce(new ApiError('rate_limited', 'x', 429))
    const { wrapper } = await render('/en/plan?minutes=180')
    const click = async () => {
      await wrapper
        .findAll('button')
        .find((b) => b.text() === 'Describe my walk')!
        .trigger('click')
      await flushPromises()
    }
    await click()
    expect(wrapper.text()).not.toContain('A gentle walk')
    expect(wrapper.text()).toContain('could not write a description we were sure of')
    await click()
    expect(wrapper.text()).toContain('could not write a description we were sure of')
    await click()
    expect(wrapper.text()).toContain('not available right now')
  })

  it('hides the button when AI is off', async () => {
    const { wrapper } = await render('/en/plan?minutes=180')
    expect(wrapper.text()).toContain('2 stops')
    expect(wrapper.findAll('button').some((b) => b.text() === 'Describe my walk')).toBe(false)
  })
})
