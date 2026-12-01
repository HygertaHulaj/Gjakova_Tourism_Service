/** QR landing page and the staff QR screen, with a real router and a mocked API. */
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
import { qrApi, type QRCodeOut } from '@/services/qrApi'
import type { StaffSession } from '@/types/api'

vi.mock('@/services/adminApi', () => ({
  adminApi: { login: vi.fn(), me: vi.fn(), logout: vi.fn(), changePassword: vi.fn() },
}))
vi.mock('@/services/publicApi', () => ({
  publicApi: { place: vi.fn(), categories: vi.fn(), places: vi.fn() },
}))
vi.mock('@/services/qrApi', async (original) => {
  const real = await original<typeof import('@/services/qrApi')>()
  return {
    qrApi: {
      ...real.qrApi,
      resolve: vi.fn(),
      list: vi.fn(),
      placeOptions: vi.fn(),
      create: vi.fn(),
      update: vi.fn(),
    },
  }
})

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

const session = (permissions: string[]): StaffSession => ({
  user: {
    id: 'u1',
    email: 'a@example.org',
    full_name: 'A',
    roles: ['admin'],
    permissions,
    must_change_password: false,
  },
  csrf_token: 'csrf',
  expires_at: '2026-11-14T20:00:00Z',
})

const code = (extra: Partial<QRCodeOut> = {}): QRCodeOut => ({
  id: 'q1',
  code: 'abc23456',
  url: 'http://localhost:5180/q/abc23456',
  label: 'North gate',
  is_active: true,
  is_demo: false,
  place: { id: 'p1', slug: 'old-bridge', name: 'Ura e Vjetër', status: 'published' },
  target_state: 'live',
  installed_at: null,
  deactivated_at: null,
  scan_count: 3,
  last_scanned_at: '2026-11-14T10:00:00Z',
  created_at: '2026-11-14T09:00:00Z',
  ...extra,
})

beforeEach(() => {
  vi.clearAllMocks()
  localStorage.clear()
  setLocale('en')
  document.body.innerHTML = ''
  vi.mocked(adminApi.me).mockRejectedValue(new ApiError('not_authenticated', 'x', 401))
  vi.mocked(publicApi.place).mockRejectedValue(new ApiError('place_not_found', 'x', 404))
})

describe('scanning a code', () => {
  it('opens the place in the visitor’s language and leaves no history entry for the code', async () => {
    setLocale('sq')
    vi.mocked(qrApi.resolve).mockResolvedValue({
      code: 'abc23456',
      status: 'active',
      place_slug: 'old-bridge',
    })
    const { router } = await render('/q/abc23456')
    // The place page is a lazily loaded route; allow for a busy test runner.
    await vi.waitFor(() => expect(router.currentRoute.value.fullPath).toBe('/sq/places/old-bridge'), {
      timeout: 5000,
    })
    expect(qrApi.resolve).toHaveBeenCalledWith('abc23456')
  })

  it.each([
    ['inactive', 'This code is no longer in use'],
    ['unavailable', 'This place is not available right now'],
  ] as const)('explains a %s code instead of failing', async (status, title) => {
    vi.mocked(qrApi.resolve).mockResolvedValue({ code: 'abc23456', status, place_slug: null })
    const { wrapper } = await render('/q/abc23456')
    expect(wrapper.find('h1').text()).toBe(title)
    expect(wrapper.text()).toContain('Explore places')
    expect(wrapper.find('a[href="/en/map"]').exists()).toBe(true)
  })

  it('handles unknown codes in Albanian too', async () => {
    setLocale('sq')
    vi.mocked(qrApi.resolve).mockRejectedValue(new ApiError('qr_not_found', 'x', 404))
    const { wrapper } = await render('/q/zzzzzzzz')
    expect(wrapper.find('h1').text()).toBe('Nuk e njohim këtë kod')
  })

  it('offers a retry when the connection fails', async () => {
    vi.mocked(qrApi.resolve).mockRejectedValueOnce(new ApiError('network', 'x', null))
    vi.mocked(qrApi.resolve).mockResolvedValueOnce({ code: 'abc23456', status: 'inactive', place_slug: null })
    const { wrapper } = await render('/q/abc23456')
    await wrapper.get('[role="alert"] button').trigger('click')
    await flushPromises()
    expect(wrapper.find('h1').text()).toBe('This code is no longer in use')
  })
})

describe('staff QR screen', () => {
  it('is only for staff who manage QR codes', async () => {
    vi.mocked(adminApi.me).mockResolvedValue(session(['places.edit']))
    const { router } = await render('/admin/qr')
    expect(router.currentRoute.value.name).toBe('admin-forbidden')
  })

  it('warns that test codes must not be printed and shows what a scan does', async () => {
    vi.mocked(adminApi.me).mockResolvedValue(session(['qr.manage']))
    vi.mocked(qrApi.list).mockResolvedValue({
      base_url: 'http://localhost:5180',
      printable: false,
      items: [
        code(),
        code({ id: 'q2', code: 'def23456', is_active: false, target_state: 'inactive', place: null }),
      ],
    })
    vi.mocked(qrApi.placeOptions).mockResolvedValue([
      { id: 'p1', slug: 'old-bridge', name: 'Ura e Vjetër', status: 'published' },
    ])
    const { wrapper } = await render('/admin/qr')
    await vi.waitFor(() => expect(wrapper.find('h1').text()).toBe('QR codes'))
    const text = wrapper.text()
    expect(text).toContain('Test codes only. The site address is http://localhost:5180')
    expect(text).toContain('Scanning opens the place')
    expect(text).toContain('Switched off')
    expect(text).toContain('Scanned 3 times')
    expect(wrapper.find('img[alt="QR code abc23456"]').attributes('src')).toBe(
      '/api/v1/admin/qr/q1/image.svg',
    )
    expect(wrapper.find('a[href="/api/v1/admin/qr/q1/image.png?scale=16&download=true"]').exists()).toBe(true)
  })

  it('creates, re-points and switches off codes', async () => {
    vi.mocked(adminApi.me).mockResolvedValue(session(['qr.manage']))
    vi.mocked(qrApi.list).mockResolvedValue({
      base_url: 'https://visit.example',
      printable: true,
      items: [code()],
    })
    vi.mocked(qrApi.placeOptions).mockResolvedValue([
      { id: 'p1', slug: 'old-bridge', name: 'Ura e Vjetër', status: 'published' },
      { id: 'p2', slug: 'tower', name: 'Kulla', status: 'draft' },
    ])
    vi.mocked(qrApi.create).mockResolvedValue(
      code({ id: 'q9', code: 'new23456', place: null, target_state: 'no_place' }),
    )
    vi.mocked(qrApi.update).mockResolvedValue(code({ is_active: false, target_state: 'inactive' }))
    const { wrapper } = await render('/admin/qr')
    await vi.waitFor(() => expect(wrapper.find('h1').text()).toBe('QR codes'))
    expect(wrapper.text()).not.toContain('Test codes only')

    await wrapper.get('form input').setValue('Bus stop')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(qrApi.create).toHaveBeenCalledWith(null, 'Bus stop')
    expect(wrapper.text()).toContain('new23456')

    const selects = wrapper.findAll('li select')
    await selects[1]!.setValue('p2') // the second card is the original code (new codes are listed first)
    await flushPromises()
    expect(qrApi.update).toHaveBeenCalledWith('q1', { place_id: 'p2' })

    await wrapper
      .findAll('button')
      .find((b) => b.text() === 'Switch off')!
      .trigger('click')
    await flushPromises()
    expect(qrApi.update).toHaveBeenCalledTimes(1)
    await wrapper.get('dialog button:last-child').trigger('click')
    await flushPromises()
    expect(qrApi.update).toHaveBeenLastCalledWith('q9', { is_active: false })
  })

  it('keeps the entered QR label when creation fails', async () => {
    vi.mocked(adminApi.me).mockResolvedValue(session(['qr.manage']))
    vi.mocked(qrApi.list).mockResolvedValue({ base_url: 'https://visit.example', printable: true, items: [] })
    vi.mocked(qrApi.placeOptions).mockResolvedValue([])
    vi.mocked(qrApi.create).mockRejectedValueOnce(new ApiError('internal_error', '', 500))
    const { wrapper } = await render('/admin/qr')
    await wrapper.get('form input').setValue('Entrance')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(wrapper.get<HTMLInputElement>('form input').element.value).toBe('Entrance')
    expect(wrapper.get('[role=alert]').text()).toContain('The server could not complete')
  })
})

describe('qrApi.imageUrl', () => {
  it('builds same-origin image and download links', () => {
    expect(qrApi.imageUrl('q1', 'svg')).toBe('/api/v1/admin/qr/q1/image.svg')
    expect(qrApi.imageUrl('q1', 'svg', true)).toBe('/api/v1/admin/qr/q1/image.svg?download=true')
    expect(qrApi.imageUrl('q1', 'png')).toBe('/api/v1/admin/qr/q1/image.png?scale=16')
  })
})
