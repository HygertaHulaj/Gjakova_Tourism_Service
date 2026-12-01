/** Explore, place page and the admin place editor, rendered with a real router and a mocked API. */
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import App from '@/App.vue'
import { i18n, setLocale } from '@/i18n'
import { installGuards, routes } from '@/router'
import { adminApi } from '@/services/adminApi'
import { adminPlacesApi } from '@/services/adminPlacesApi'
import { ApiError } from '@/services/http'
import { publicApi } from '@/services/publicApi'
import type { PlaceAdminDetail, PlaceDetail, PlaceSummary, StaffSession } from '@/types/api'

vi.mock('@/services/publicApi', () => ({
  publicApi: { categories: vi.fn(), places: vi.fn(), place: vi.fn() },
}))
vi.mock('@/services/adminApi', () => ({
  adminApi: { login: vi.fn(), me: vi.fn(), logout: vi.fn(), changePassword: vi.fn() },
}))
vi.mock('@/services/adminPlacesApi', () => ({
  adminPlacesApi: {
    categories: vi.fn(),
    list: vi.fn(),
    get: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    setHours: vi.fn(),
    transition: vi.fn(),
    upload: vi.fn(),
    updateMedia: vi.fn(),
    deleteMedia: vi.fn(),
  },
}))

const image = {
  urls: { sm: '/media/a/sm.webp', md: '/media/a/md.webp', lg: '/media/a/lg.webp' },
  width: 1600,
  height: 1200,
  alt: 'Stone tower at dusk',
  caption: null,
  credit: 'Municipality',
}

const summary = (slug: string, name: string, extra: Partial<PlaceSummary> = {}): PlaceSummary => ({
  slug,
  locale: 'en',
  name,
  short_description: `${name} short`,
  category: { slug: 'heritage', name: 'Heritage' },
  latitude: 42.38,
  longitude: 20.43,
  visit_duration_minutes: 30,
  is_free: true,
  admission_fee: null,
  currency: 'EUR',
  wheelchair_access: 'yes',
  is_demo: false,
  image: null,
  has_model_3d: false,
  ...extra,
})

const detail: PlaceDetail = {
  ...summary('stone-tower', 'Stone Tower', { image, is_free: false, admission_fee: '2.00' }),
  description: 'A tower.',
  history: 'Built long ago.',
  address: 'Main street 1',
  price_notes: 'Students 1 €',
  accessibility_notes: 'Ramp at the side entrance',
  phone: '+383 390 000 000',
  email: null,
  website: 'https://example.org',
  opening_hours: {
    mode: 'regular',
    timezone: 'Europe/Belgrade',
    weekly: [{ weekday: 0, opens_at: '09:00:00', closes_at: '17:00:00' }],
    exceptions: [{ date: '2026-12-25', is_closed: true, opens_at: null, closes_at: null, note: 'Holiday' }],
    notes: null,
  },
  images: [image],
  model_3d: null,
  nearby: [
    {
      slug: 'old-bridge',
      name: 'Old Bridge',
      category: { slug: 'heritage', name: 'Heritage' },
      distance_meters: 650,
      image: null,
    },
  ],
  verified_at: '2026-11-14T10:00:00Z',
  updated_at: '2026-11-14T10:00:00Z',
}

const staff = (roles: string[], permissions: string[]): StaffSession => ({
  user: {
    id: 'u1',
    email: 'x@example.org',
    full_name: 'X',
    roles: roles as never,
    permissions,
    must_change_password: false,
  },
  csrf_token: 'csrf',
  expires_at: '2026-11-14T20:00:00Z',
})

function adminDetail(extra: Partial<PlaceAdminDetail> = {}): PlaceAdminDetail {
  return {
    id: '11111111-1111-1111-1111-111111111111',
    slug: 'stone-tower',
    slug_locked: false,
    category_id: 'c1',
    latitude: '42.380300',
    longitude: '20.430800',
    visit_duration_minutes: 30,
    phone: null,
    email: null,
    website: null,
    is_free: true,
    admission_fee: null,
    currency: 'EUR',
    wheelchair_access: 'unknown',
    verification_source: null,
    verified_at: null,
    status: 'draft',
    is_demo: false,
    review_note: null,
    submitted_at: null,
    submitted_by: null,
    approved_at: null,
    approved_by: null,
    published_at: null,
    created_at: '2026-11-14T10:00:00Z',
    updated_at: '2026-11-14T10:00:00Z',
    translations: {
      sq: {
        name: 'Kulla',
        short_description: 'Kullë',
        description: null,
        history: null,
        address: null,
        price_notes: null,
        accessibility_notes: null,
        opening_notes: null,
      },
    },
    opening_hours: { mode: 'unknown', weekly: [], exceptions: [] },
    media: [],
    issues: [
      { code: 'missing_translation', severity: 'blocking', locale: 'en' },
      { code: 'no_public_photo', severity: 'warning', locale: null },
    ],
    editable: true,
    media_editable: true,
    allowed_actions: ['submit'],
    ...extra,
  }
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
  vi.mocked(publicApi.categories).mockResolvedValue([
    { slug: 'heritage', name: 'Heritage', icon: 'landmark', place_count: 2 },
    { slug: 'food-and-drink', name: 'Food and drink', icon: 'utensils', place_count: 0 },
  ])
  vi.mocked(publicApi.places).mockResolvedValue({
    items: [summary('stone-tower', 'Stone Tower', { image }), summary('old-bridge', 'Old Bridge')],
    total: 3,
    page: 1,
    size: 12,
    pages: 1,
  })
  vi.mocked(publicApi.place).mockResolvedValue(detail)
  vi.mocked(adminApi.me).mockRejectedValue(new ApiError('not_authenticated', 'x', 401))
  vi.mocked(adminPlacesApi.categories).mockResolvedValue([
    { id: 'c1', slug: 'heritage', name_sq: 'Trashëgimi', name_en: 'Heritage' },
  ])
})

describe('explore', () => {
  it('lists places with photos and hides empty categories', async () => {
    const { wrapper } = await render('/en/explore')
    expect(publicApi.places).toHaveBeenCalledWith('en', {
      category: undefined,
      q: undefined,
      page: 1,
      size: 12,
    })
    expect(wrapper.text()).toContain('3 places')
    expect(wrapper.get('img[alt="Stone tower at dusk"]').attributes('srcset')).toContain(
      '/media/a/lg.webp 1600w',
    )
    expect(wrapper.text()).not.toContain('Food and drink')
  })

  it('filters by category and search through the URL', async () => {
    const { wrapper, router } = await render('/en/explore')
    const heritage = wrapper.findAll('button').find((b) => b.text().startsWith('Heritage'))!
    await heritage.trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ category: 'heritage' })
    await wrapper.get('input[type="search"]').setValue('tower')
    await wrapper.get('form[role="search"]').trigger('submit')
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ category: 'heritage', q: 'tower' })
    expect(publicApi.places).toHaveBeenLastCalledWith('en', {
      category: 'heritage',
      q: 'tower',
      page: 1,
      size: 12,
    })
  })

  it('keeps search when switching to businesses and resets the incompatible category', async () => {
    const { wrapper, router } = await render('/en/explore?category=heritage&q=tower')
    vi.mocked(publicApi.places).mockResolvedValueOnce({
      items: [summary('craft-shop', 'Craft Shop', { kind: 'business' })],
      total: 1,
      page: 1,
      size: 12,
      pages: 1,
    })
    const type = wrapper.get('[aria-label="Location type"]')
    await type
      .findAll('button')
      .find((button) => button.text() === 'Local businesses')!
      .trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ kind: 'business', q: 'tower' })
    expect(publicApi.categories).toHaveBeenLastCalledWith('en', 'business')
    expect(publicApi.places).toHaveBeenLastCalledWith('en', {
      kind: 'business',
      q: 'tower',
      page: 1,
      size: 12,
      category: undefined,
    })
    expect(wrapper.get('article').text()).toContain('Local business')
  })

  it('appends the next page', async () => {
    const { wrapper } = await render('/en/explore')
    vi.mocked(publicApi.places).mockResolvedValueOnce({
      items: [summary('third', 'Third')],
      total: 3,
      page: 2,
      size: 12,
      pages: 1,
    })
    await wrapper
      .findAll('button')
      .find((b) => b.text() === 'Show more places')!
      .trigger('click')
    await flushPromises()
    expect(wrapper.findAll('article')).toHaveLength(3)
    expect(wrapper.findAll('button').some((b) => b.text() === 'Show more places')).toBe(false)
  })

  it('offers to clear filters when nothing matches', async () => {
    vi.mocked(publicApi.places).mockResolvedValue({ items: [], total: 0, page: 1, size: 12, pages: 0 })
    const { wrapper, router } = await render('/en/explore?q=zzz')
    expect(wrapper.text()).toContain('No places match these filters.')
    await wrapper
      .findAll('button')
      .find((b) => b.text() === 'Clear filters')!
      .trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({})
  })
})

describe('place page', () => {
  it('opens photos full screen with keyboard navigation and shows open-access hours honestly', async () => {
    const second = {
      ...image,
      urls: { sm: '/b/sm.webp', md: '/b/md.webp', lg: '/b/lg.webp' },
      alt: 'Canyon at dusk',
    }
    vi.mocked(publicApi.place).mockResolvedValue({
      ...detail,
      images: [image, second],
      opening_hours: { ...detail.opening_hours, mode: 'open_access', weekly: [], exceptions: [] },
    })
    const { wrapper } = await render('/en/places/stone-tower')
    expect(wrapper.text()).toContain('Open access, no set opening hours')
    expect(wrapper.text()).not.toContain('Open at all times')
    await wrapper.get('button[aria-label="View photo 1 of 2 full screen"]').trigger('click')
    const dialog = wrapper.get('[role="dialog"]')
    expect(dialog.attributes('aria-modal')).toBe('true')
    expect(dialog.text()).toContain('Photo 1 of 2')
    expect(dialog.text()).toContain('Photo: Municipality')
    await dialog.trigger('keydown', { key: 'ArrowRight' })
    expect(wrapper.get('[role="dialog"] img').attributes('alt')).toBe('Canyon at dusk')
    await wrapper.get('[role="dialog"]').trigger('keydown', { key: 'Escape' })
    expect(wrapper.find('[role="dialog"]').exists()).toBe(false)
  })

  it('shows the facts a visitor needs', async () => {
    const { wrapper } = await render('/en/places/stone-tower')
    const text = wrapper.text()
    expect(wrapper.find('h1').text()).toBe('Stone Tower')
    expect(text).toContain('2.00 €')
    expect(text).toContain('Students 1 €')
    expect(text).toContain('Wheelchair accessible')
    expect(text).toContain('Monday')
    expect(text).toContain('09:00–17:00')
    expect(text).toContain('25 December 2026')
    expect(text).toContain('Photo: Municipality')
    expect(text).toContain('650 m away')
    expect(wrapper.get('a[href^="tel:"]').attributes('href')).toBe('tel:+383390000000')
    const web = wrapper.get('a[href="https://example.org"]')
    expect(web.attributes('rel')).toBe('noopener noreferrer')
    expect(document.title).toBe('Stone Tower – Visit Gjakova')
  })

  it('shows Albanian services, municipal review date and directions for a business', async () => {
    vi.mocked(publicApi.place).mockResolvedValue({
      ...detail,
      kind: 'business',
      services: 'Punime druri',
      name: 'Punëtori',
    })
    const { wrapper } = await render('/sq/places/workshop')
    expect(wrapper.text()).toContain('Biznes lokal')
    expect(wrapper.text()).toContain('Shërbimet e ofruara')
    expect(wrapper.text()).toContain('Punime druri')
    expect(wrapper.text()).toContain('Shqyrtuar nga Komuna')
    expect(wrapper.get('a[href*="destination="]').attributes('href')).toContain('42.38%2C20.43')
  })

  it('marks demo content clearly', async () => {
    vi.mocked(publicApi.place).mockResolvedValue({ ...detail, is_demo: true })
    const { wrapper } = await render('/en/places/stone-tower')
    expect(wrapper.get('[role="note"]').text()).toContain('sample information for demonstration')
  })

  it('explains when a place is not available', async () => {
    vi.mocked(publicApi.place).mockRejectedValue(new ApiError('place_not_found', 'x', 404))
    const { wrapper } = await render('/en/places/gone')
    expect(wrapper.find('h1').text()).toBe('This place is not available')
  })
})

describe('admin place editor', () => {
  it('lists places for content staff only', async () => {
    vi.mocked(adminApi.me).mockResolvedValue(staff(['admin'], ['users.manage']))
    const { router } = await render('/admin/places')
    expect(router.currentRoute.value.name).toBe('admin-forbidden')
  })

  it('shows the checklist and the actions the server allows', async () => {
    vi.mocked(adminApi.me).mockResolvedValue(staff(['editor'], ['places.edit', 'media.manage']))
    vi.mocked(adminPlacesApi.get).mockResolvedValue(adminDetail())
    const { wrapper } = await render('/admin/places/11111111-1111-1111-1111-111111111111')
    await vi.waitFor(() => expect(wrapper.find('h1').text()).toBe('Kulla'))
    expect(wrapper.text()).toContain('Add the English texts.')
    expect(wrapper.text()).toContain('No photo with confirmed rights yet.')
    const submit = wrapper.findAll('button').find((b) => b.text() === 'Send for review')!
    expect(submit.attributes('disabled')).toBeDefined() // blocked until the checklist is complete
  })

  it('runs a workflow step and shows the result', async () => {
    vi.mocked(adminApi.me).mockResolvedValue(staff(['approver'], ['places.review']))
    vi.mocked(adminPlacesApi.get).mockResolvedValue(
      adminDetail({
        status: 'in_review',
        editable: false,
        issues: [],
        allowed_actions: ['approve', 'reject'],
      }),
    )
    vi.mocked(adminPlacesApi.transition).mockResolvedValue(
      adminDetail({
        status: 'published',
        editable: true,
        issues: [],
        allowed_actions: ['unpublish', 'archive'],
      }),
    )
    const { wrapper } = await render('/admin/places/11111111-1111-1111-1111-111111111111')
    await vi.waitFor(() => expect(wrapper.text()).toContain('Approve and publish'))
    expect(wrapper.text()).toContain('You can view this place but not change it')
    expect(wrapper.find('fieldset').attributes('disabled')).toBeDefined()
    await wrapper
      .findAll('button')
      .find((b) => b.text() === 'Approve and publish')!
      .trigger('click')
    await flushPromises()
    expect(adminPlacesApi.transition).toHaveBeenCalledWith(
      '11111111-1111-1111-1111-111111111111',
      'approve',
      undefined,
    )
    expect(wrapper.text()).toContain('Published.')
    expect(wrapper.text()).toContain('Your changes go live immediately')
  })

  it('requires a message when sending a place back', async () => {
    vi.mocked(adminApi.me).mockResolvedValue(staff(['approver'], ['places.review']))
    vi.mocked(adminPlacesApi.get).mockResolvedValue(
      adminDetail({
        status: 'in_review',
        editable: false,
        issues: [],
        allowed_actions: ['approve', 'reject'],
      }),
    )
    vi.mocked(adminPlacesApi.transition).mockResolvedValue(adminDetail({ review_note: 'Fix hours' }))
    const { wrapper } = await render('/admin/places/11111111-1111-1111-1111-111111111111')
    await vi.waitFor(() => expect(wrapper.text()).toContain('Send back to editor'))
    await wrapper
      .findAll('button')
      .find((b) => b.text() === 'Send back to editor')!
      .trigger('click')
    const confirm = wrapper.findAll('button').find((b) => b.text() === 'Send back to editor')!
    expect(confirm.attributes('disabled')).toBeDefined()
    await wrapper.get('#workflow-note').setValue('Fix hours')
    await confirm.trigger('click')
    await flushPromises()
    expect(adminPlacesApi.transition).toHaveBeenCalledWith(
      '11111111-1111-1111-1111-111111111111',
      'reject',
      'Fix hours',
    )
    expect(wrapper.text()).toContain('Feedback from the approver')
  })

  it('creates a draft and opens it', async () => {
    vi.mocked(adminApi.me).mockResolvedValue(staff(['editor'], ['places.edit', 'media.manage']))
    vi.mocked(adminPlacesApi.create).mockResolvedValue(adminDetail())
    vi.mocked(adminPlacesApi.get).mockResolvedValue(adminDetail())
    const { wrapper, router } = await render('/admin/places/new')
    await vi.waitFor(() => expect(wrapper.find('h1').text()).toBe('New place'))
    await wrapper.get('select').setValue('c1')
    await wrapper.find('input[inputmode="decimal"]').setValue('42.38')
    await wrapper.findAll('input[inputmode="decimal"]')[1]!.setValue('20.43')
    const nameInputs = wrapper.findAll('input[maxlength="200"]')
    await nameInputs[0]!.setValue('Kulla')
    await wrapper.findAll('form')[0]!.trigger('submit')
    await flushPromises()
    expect(adminPlacesApi.create).toHaveBeenCalledWith(
      expect.objectContaining({
        category_id: 'c1',
        latitude: '42.38',
        translations: { sq: expect.objectContaining({ name: 'Kulla' }) },
      }),
    )
    await vi.waitFor(() => expect(router.currentRoute.value.name).toBe('admin-place'))
  })

  it('shows server-side validation errors in the interface language', async () => {
    vi.mocked(adminApi.me).mockResolvedValue(staff(['editor'], ['places.edit', 'media.manage']))
    vi.mocked(adminPlacesApi.get).mockResolvedValue(adminDetail())
    vi.mocked(adminPlacesApi.update).mockRejectedValue(new ApiError('slug_taken', 'x', 409, 'req-11112222'))
    const { wrapper } = await render('/admin/places/11111111-1111-1111-1111-111111111111')
    await vi.waitFor(() => expect(wrapper.find('h1').text()).toBe('Kulla'))
    await wrapper.findAll('form')[0]!.trigger('submit')
    await flushPromises()
    expect(wrapper.get('[role="alert"]').text()).toContain(
      'This web address is already used by another place.',
    )
  })
})
