import { flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import App from '@/App.vue'
import { useNotifications } from '@/composables/useNotifications'
import { i18n } from '@/i18n'
import { installGuards, routes } from '@/router'
import { ApiError } from '@/services/http'
import { ownerApi } from '@/services/ownerApi'
import type { BusinessDraft, BusinessText, OwnerSession, Submission } from '@/types/owner'

vi.mock('@/services/ownerApi', () => ({
  configureOwnerSession: vi.fn(),
  ownerApi: {
    register: vi.fn(),
    verify: vi.fn(),
    me: vi.fn(),
    login: vi.fn(),
    logout: vi.fn(),
    list: vi.fn(),
    create: vi.fn(),
    submission: vi.fn(),
    options: vi.fn(),
    save: vi.fn(),
    submit: vi.fn(),
  },
}))

const session: OwnerSession = {
  user: {
    id: 'owner-1',
    email: 'owner@example.org',
    full_name: 'Example Owner',
    phone: null,
    email_verified_at: '2026-11-20T12:00:00Z',
  },
  csrf_token: 'owner-csrf',
  expires_at: '2026-11-20T22:00:00Z',
}
const draftText: BusinessText = {
  short_description: '',
  description: '',
  accessibility: '',
  services: '',
  price_notes: '',
}
const draft: BusinessDraft = {
  name: '',
  category_id: null,
  sq: { ...draftText },
  en: { ...draftText },
  address: '',
  latitude: null,
  longitude: null,
  phone: '',
  public_email: null,
  website: '',
  hours: { mode: 'unknown', weekly: [], exceptions: [] },
  wheelchair_access: 'unknown',
  registration_identifier: '',
  owner_declaration: false,
  photos: [],
  primary_photo_id: null,
}
const request: Submission = {
  id: 'draft-1',
  business_id: 'business-1',
  status: 'draft',
  revision: 1,
  submitted_at: null,
  owner_feedback: null,
  updated_at: '2026-11-20T12:00:00Z',
  history: [],
  draft,
}

const mounts: { unmount: () => void }[] = []

async function render(path: string) {
  const pinia = createPinia()
  setActivePinia(pinia)
  const router = createRouter({ history: createMemoryHistory(), routes })
  installGuards(router)
  await router.push(path)
  await router.isReady()
  const wrapper = mount(App, { global: { plugins: [pinia, router, i18n] }, attachTo: document.body })
  mounts.push(wrapper)
  await flushPromises()
  return { wrapper, router }
}

beforeEach(() => {
  const { notices, dismiss } = useNotifications()
  for (const notice of notices) dismiss(notice.id)
  vi.resetAllMocks()
  localStorage.clear()
  vi.mocked(ownerApi.me).mockResolvedValue(session)
  vi.mocked(ownerApi.options).mockResolvedValue({
    categories: [{ id: 'category', slug: 'crafts', name_en: 'Crafts', name_sq: 'Zanate' }],
    max_image_bytes: 1048576,
    max_photos: 8,
    registration_number_required: false,
  })
  vi.mocked(ownerApi.list).mockResolvedValue({ items: [], page: 1, size: 20, pages: 0, total: 0 })
})

afterEach(() => {
  for (const wrapper of mounts.splice(0)) wrapper.unmount()
})

describe('owner portal flows', () => {
  it('redirects a private route to the dedicated sign-in, then enters the owner dashboard', async () => {
    vi.mocked(ownerApi.me).mockRejectedValue(new ApiError('not_authenticated', '', 401))
    vi.mocked(ownerApi.login).mockResolvedValue(session)
    const { wrapper, router } = await render('/en/business/profile')
    expect(router.currentRoute.value.name).toBe('owner-login')
    await wrapper.get('input[type=email]').setValue('owner@example.org')
    await wrapper.get('input[type=password]').setValue('Example-password-123')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(ownerApi.login).toHaveBeenCalledWith('owner@example.org', 'Example-password-123')
    await vi.waitFor(() => {
      expect(router.currentRoute.value.name).toBe('owner-dashboard')
      expect(wrapper.get('h1').text()).toBe('My businesses')
    })
  })

  it('registers in Albanian and shows inbox instructions', async () => {
    vi.mocked(ownerApi.register).mockResolvedValue({} as Awaited<ReturnType<typeof ownerApi.register>>)
    const { wrapper } = await render('/sq/business/register')
    expect(wrapper.get('h1').text()).toBe('Krijo llogari biznesi')
    await wrapper.get('input[autocomplete=name]').setValue('Pronari Shembull')
    await wrapper.get('input[type=email]').setValue('owner@example.org')
    await wrapper.get('input[type=password]').setValue('Example-password-123')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(ownerApi.register).toHaveBeenCalledWith(
      'owner@example.org',
      'Pronari Shembull',
      'Example-password-123',
    )
    expect(wrapper.get('[role=status]').text()).toContain('kontrollo emailin')
  })

  it('removes the verification secret from the address and confirms it explicitly', async () => {
    const token = 'a'.repeat(43)
    vi.mocked(ownerApi.verify).mockResolvedValue({} as Awaited<ReturnType<typeof ownerApi.verify>>)
    const { wrapper, router } = await render('/en/business/verify-email#token=' + token)
    expect(router.currentRoute.value.hash).toBe('')
    expect(ownerApi.verify).not.toHaveBeenCalled()
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(ownerApi.verify).toHaveBeenCalledWith(token)
    expect(wrapper.get('[role=status]').text()).toContain('Your email is verified')
  })

  it.each([
    [
      'en',
      'Returned for corrections',
      'Resubmit for review',
      'Your proposal was sent for municipal review.',
      'Crafts',
    ],
    [
      'sq',
      'E kthyer për korrigjime',
      'Ridërgo për shqyrtim',
      'Propozimi juaj u dërgua për shqyrtim në Komunë.',
      'Zanate',
    ],
  ])(
    'resubmits a returned request in %s and renders its frozen revision',
    async (locale, returned, action, success, category) => {
      const saved = {
        ...request,
        revision: 4,
        status: 'returned' as const,
        owner_feedback: 'Address correction',
      }
      vi.mocked(ownerApi.submission).mockResolvedValue(saved)
      vi.mocked(ownerApi.save).mockImplementation(async (_id, _revision, updated) => ({
        ...saved,
        revision: 5,
        draft: updated,
      }))
      vi.mocked(ownerApi.submit).mockResolvedValue({
        ...saved,
        revision: 6,
        status: 'submitted',
        history: [{ id: 'version-1', revision: 6, created_at: saved.updated_at, draft }],
      })
      const { wrapper } = await render('/' + locale + '/business/submissions/draft-1/edit')
      expect(wrapper.text()).toContain(returned)
      expect(wrapper.text()).toContain(category)
      expect(wrapper.text()).toContain('Address correction')
      await wrapper.get('input[maxlength="200"]').setValue('Revised workshop')
      await wrapper.get('textarea[lang=sq]').setValue('Punëtori')
      const button = wrapper.findAll('button').find((item) => item.text() === action)
      await button?.trigger('click')
      await flushPromises()
      expect(ownerApi.save).toHaveBeenCalledWith(
        'draft-1',
        4,
        expect.objectContaining({
          name: 'Revised workshop',
          sq: expect.objectContaining({ short_description: 'Punëtori' }),
        }),
      )
      expect(ownerApi.submit).toHaveBeenCalledWith('draft-1', 5)
      expect(wrapper.get('[role=status]').text()).toContain(success)
      expect(wrapper.get('input[maxlength="200"]').element.closest('fieldset')?.disabled).toBe(true)
    },
  )
})
