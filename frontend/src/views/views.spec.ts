/** Rendering tests for routing, layouts and views with a real router and a mocked API. */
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

vi.mock('@/services/publicApi', () => ({
  publicApi: { categories: vi.fn(), places: vi.fn(), map: vi.fn(), plan: vi.fn(), features: vi.fn() },
}))
vi.mock('@/services/adminApi', () => ({
  adminApi: { login: vi.fn(), me: vi.fn(), logout: vi.fn(), changePassword: vi.fn() },
}))

const place = {
  slug: 'demo-museum-2',
  locale: 'sq',
  name: '[DEMO] Vend shembull 2',
  short_description: 'Përshkrim',
  category: { slug: 'museums', name: 'Muze' },
  latitude: 42.38,
  longitude: 20.43,
  visit_duration_minutes: 60,
  is_free: false,
  admission_fee: '2.00',
  currency: 'EUR',
  wheelchair_access: 'yes' as const,
  is_demo: true,
  image: null,
  has_model_3d: false,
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
  localStorage.clear()
  setLocale('sq')
  vi.mocked(publicApi.categories).mockResolvedValue([
    { slug: 'museums', name: 'Muze', icon: 'landmark', place_count: 1 },
  ])
  vi.mocked(publicApi.places).mockResolvedValue({ items: [place], total: 1, page: 1, size: 6, pages: 1 })
  vi.mocked(publicApi.map).mockResolvedValue([])
  vi.mocked(publicApi.features).mockResolvedValue({ ai: false })
  vi.mocked(adminApi.me).mockRejectedValue(new ApiError('not_authenticated', 'x', 401))
  document.body.innerHTML = ''
})

describe('public site', () => {
  it('redirects / to the preferred language', async () => {
    setLocale('en')
    const { router } = await render('/')
    expect(router.currentRoute.value.fullPath).toBe('/en')
  })

  it('adds the language to paths without one', async () => {
    const { router } = await render('/explore')
    expect(router.currentRoute.value.fullPath).toBe('/sq/explore')
  })

  it('renders the home page with data from the API in the URL language', async () => {
    const { wrapper } = await render('/sq')
    expect(wrapper.find('h1').text()).toBe('Gjakova, mes çarshisë dhe lumit')
    expect(publicApi.places).toHaveBeenCalledWith('sq', { size: 6 })
    expect(wrapper.text()).toContain('[DEMO] Vend shembull 2')
    expect(wrapper.text()).toContain('Të dhëna demo')
    expect(wrapper.text()).toContain('60 min')
    expect(document.title).toBe('Vizito Gjakovën')
  })

  it('switches language and keeps the page', async () => {
    const { wrapper, router } = await render('/sq/plan')
    await wrapper.get('button[lang="en"]').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.fullPath).toBe('/en/plan')
    expect(document.documentElement.lang).toBe('en')
    expect(wrapper.find('h1').text()).toBe('Plan a visit')
    expect(document.title).toBe('Plan a visit – Visit Gjakova')
  })

  it('shows a translated error without diagnostic identifiers and retries', async () => {
    vi.mocked(publicApi.places).mockRejectedValueOnce(
      new ApiError('internal_error', 'x', 500, 'req-12345678'),
    )
    const { wrapper } = await render('/en')
    const alert = wrapper.get('[role="alert"]')
    expect(alert.text()).toContain('The server could not complete the request.')
    expect(alert.text()).toContain('contact the municipal tourism office')
    expect(alert.text()).not.toContain('req-12345678')
    await alert.get('button').trigger('click')
    await flushPromises()
    expect(wrapper.find('[role="alert"]').exists()).toBe(false)
    expect(wrapper.text()).toContain('[DEMO] Vend shembull 2')
  })

  it('shows a not-found page for unknown paths', async () => {
    const { wrapper } = await render('/en/nowhere')
    expect(wrapper.find('h1').text()).toBe('Page not found')
  })

  it('has a skip link and labelled navigation', async () => {
    const { wrapper } = await render('/en')
    expect(wrapper.get('a[href="#main"]').text()).toBe('Skip to content')
    expect(wrapper.findAll('nav[aria-label="Main"]').length).toBe(2) // header + phone bar
  })
})

describe('admin area', () => {
  it('sends anonymous visitors to sign-in', async () => {
    const { router, wrapper } = await render('/admin')
    expect(router.currentRoute.value.name).toBe('admin-login')
    expect(wrapper.find('h1').text()).toBe('Hyrja për stafin')
  })

  it('signs in, shows the dashboard with roles in plain language', async () => {
    vi.mocked(adminApi.login).mockResolvedValue({
      user: {
        id: '1',
        email: 'ana@example.org',
        full_name: 'Ana Krasniqi',
        roles: ['editor'],
        permissions: ['places.edit'],
        must_change_password: false,
      },
      csrf_token: 'csrf',
      expires_at: '2026-11-14T20:00:00Z',
    })
    setLocale('en')
    const { router, wrapper } = await render('/admin/login')
    await wrapper.get('input[type="email"]').setValue('ana@example.org')
    await wrapper.get('input[type="password"]').setValue('secret-password')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    // Lazy route chunks load asynchronously; wait for the navigation to finish.
    await vi.waitFor(() => expect(wrapper.find('h1').text()).toBe('Welcome, Ana Krasniqi'))
    expect(router.currentRoute.value.name).toBe('admin-dashboard')
    expect(wrapper.text()).toContain('Editor')
    expect(wrapper.text()).toContain('Create and edit places, translations and opening hours')
  })

  it('goes to the password page first with a temporary password', async () => {
    vi.mocked(adminApi.login).mockResolvedValue({
      user: {
        id: '1',
        email: 'ana@example.org',
        full_name: 'Ana',
        roles: ['admin'],
        permissions: ['users.manage'],
        must_change_password: true,
      },
      csrf_token: 'csrf',
      expires_at: '2026-11-14T20:00:00Z',
    })
    const { router, wrapper } = await render('/admin/login')
    await wrapper.get('input[type="email"]').setValue('ana@example.org')
    await wrapper.get('input[type="password"]').setValue('temporary-pass')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    await vi.waitFor(() => expect(router.currentRoute.value.name).toBe('admin-password'))
  })

  it('shows a translated sign-in error without leaving the page', async () => {
    vi.mocked(adminApi.login).mockRejectedValue(new ApiError('invalid_credentials', 'x', 401, 'req-87654321'))
    const { router, wrapper } = await render('/admin/login')
    await wrapper.get('input[type="email"]').setValue('ana@example.org')
    await wrapper.get('input[type="password"]').setValue('wrong')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(router.currentRoute.value.name).toBe('admin-login')
    expect(wrapper.get('[role="alert"]').text()).toContain('Email-i ose fjalëkalimi është i pasaktë.')
  })
})
