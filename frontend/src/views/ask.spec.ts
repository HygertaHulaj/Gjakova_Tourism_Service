/** Visitor assistant page and the staff knowledge page, with a real router and a mocked API. */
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
import { knowledgeApi } from '@/services/knowledgeApi'
import { publicApi } from '@/services/publicApi'
import type { AssistantOut, AssistantSource, KnowledgeDocument, StaffSession } from '@/types/api'

vi.mock('@/services/publicApi', () => ({ publicApi: { ask: vi.fn() } }))
vi.mock('@/services/adminApi', () => ({
  adminApi: { login: vi.fn(), me: vi.fn(), logout: vi.fn(), changePassword: vi.fn() },
}))
vi.mock('@/services/adminPlacesApi', () => ({ adminPlacesApi: { list: vi.fn() } }))
vi.mock('@/services/knowledgeApi', () => ({
  knowledgeApi: {
    list: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    act: vi.fn(),
    extract: vi.fn(),
    search: vi.fn(),
  },
}))

const source = (extra: Partial<AssistantSource> = {}): AssistantSource => ({
  id: 'S1',
  type: 'place',
  title: 'Glass Museum',
  place_slug: 'glass-museum',
  place_name: 'Glass Museum',
  source_label: null,
  source_url: null,
  snippet: 'Opening hours: Monday 09:00–16:00.',
  locale: 'en',
  is_demo: false,
  ...extra,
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

async function askQuestion(wrapper: Awaited<ReturnType<typeof render>>['wrapper'], text: string) {
  await wrapper.get('textarea').setValue(text)
  await wrapper.get('form').trigger('submit')
  await flushPromises()
}

beforeEach(() => {
  vi.clearAllMocks()
  localStorage.clear()
  setLocale('en')
  document.body.innerHTML = ''
  vi.mocked(adminApi.me).mockRejectedValue(new ApiError('not_authenticated', 'x', 401))
})

describe('ask page', () => {
  it('shows a checked answer with linked sources, and keeps the question out of the URL', async () => {
    const answer: AssistantOut = {
      mode: 'ai',
      answer: 'The Glass Museum opens at 09:00 on weekdays.',
      notice: null,
      sources: [
        source(),
        source({
          id: 'S2',
          type: 'document',
          title: 'Lantern Festival',
          place_slug: null,
          place_name: null,
          source_label: 'Tourism office leaflet',
          source_url: 'https://example.org/leaflet',
          locale: 'sq',
          is_demo: true,
        }),
      ],
    }
    vi.mocked(publicApi.ask).mockResolvedValue(answer)
    const { wrapper, router } = await render('/en/ask')
    expect(wrapper.find('h1').text()).toBe('Ask about Gjakova')

    await askQuestion(wrapper, '  When does the Glass Museum open?  ')
    expect(publicApi.ask).toHaveBeenCalledWith('en', 'When does the Glass Museum open?')
    expect(router.currentRoute.value.fullPath).toBe('/en/ask')

    const text = wrapper.text()
    expect(text).toContain('Answer from verified information')
    expect(text).toContain('The Glass Museum opens at 09:00 on weekdays.')
    expect(text).toContain('checked against them')
    expect(wrapper.get('a[href="/en/places/glass-museum"]').text()).toBe('Glass Museum')
    expect(text).toContain('Source: Tourism office leaflet')
    expect(wrapper.get('a[href="https://example.org/leaflet"]').attributes('rel')).toBe('noopener noreferrer')
    expect(text).toContain('In Albanian')
    expect(text).toContain('Demo data')
  })

  it.each([
    ['ai_off', 'Verified information matching your question', 'published pages that match'],
    ['ai_unavailable', 'Verified information matching your question', 'not available at the moment'],
    ['not_in_sources', 'No direct answer found', 'may be related'],
    ['unverified_answer', 'No direct answer found', 'could not write an answer we were sure of'],
  ] as const)('explains search results honestly (%s)', async (notice, heading, explanation) => {
    vi.mocked(publicApi.ask).mockResolvedValue({ mode: 'search', answer: null, notice, sources: [source()] })
    const { wrapper } = await render('/en/ask')
    await askQuestion(wrapper, 'When does the Glass Museum open?')
    expect(wrapper.find('h2').text()).toBe(heading)
    expect(wrapper.text()).toContain(explanation)
    expect(wrapper.text()).not.toContain('Answer from verified information')
  })

  it('says when there is no verified information, in Albanian', async () => {
    vi.mocked(publicApi.ask).mockResolvedValue({ mode: 'none', answer: null, notice: null, sources: [] })
    const { wrapper } = await render('/sq/ask')
    await wrapper.findAll('ul button')[0]!.trigger('click') // an example question
    await flushPromises()
    expect(publicApi.ask).toHaveBeenCalledWith('sq', 'Kur është i hapur muzeu?')
    expect(wrapper.find('h2').text()).toBe('Nuk kemi informata të verifikuara për këtë')
    expect(wrapper.find('a[href="/sq/explore"]').exists()).toBe(true)
  })

  it('shows a translated error when asking too often', async () => {
    vi.mocked(publicApi.ask).mockRejectedValue(new ApiError('rate_limited', 'x', 429))
    const { wrapper } = await render('/en/ask')
    await askQuestion(wrapper, 'Where is the bridge?')
    expect(wrapper.find('[role="alert"]').exists()).toBe(true)
  })
})

describe('knowledge page (staff)', () => {
  const doc = (extra: Partial<KnowledgeDocument> = {}): KnowledgeDocument => ({
    id: 'd1',
    title: 'Practical tips',
    locale: 'en',
    body: '# Parking\nThe test car park is free on Sundays.',
    source_label: 'Tourism office',
    source_url: null,
    place_id: null,
    place_slug: null,
    status: 'draft',
    is_demo: false,
    indexed_chunks: 0,
    approved_at: null,
    updated_at: '2026-11-14T20:00:00Z',
    own: false,
    allowed_actions: ['edit', 'approve', 'archive'],
    ...extra,
  })
  const session = (permissions: string[]): StaffSession => ({
    user: {
      id: 'u1',
      email: 'x@example.org',
      full_name: 'X',
      roles: [] as never,
      permissions,
      must_change_password: false,
    },
    csrf_token: 'csrf',
    expires_at: '2026-11-14T22:00:00Z',
  })

  it('lets an approver approve a document and test the search', async () => {
    vi.mocked(adminApi.me).mockResolvedValue(session(['places.edit', 'places.review']))
    vi.mocked(adminPlacesApi.list).mockResolvedValue({ items: [], total: 0, page: 1, size: 100, pages: 0 })
    vi.mocked(knowledgeApi.list).mockResolvedValue([doc()])
    vi.mocked(knowledgeApi.act).mockResolvedValue(
      doc({ status: 'approved', indexed_chunks: 1, allowed_actions: ['edit', 'archive'] }),
    )
    vi.mocked(knowledgeApi.search).mockResolvedValue([
      {
        title: 'Practical tips: Parking',
        kind: 'document',
        locale: 'en',
        score: 3.21,
        place_id: null,
        document_id: 'd1',
        content: 'The test car park is free on Sundays.',
      },
    ])
    const { wrapper } = await render('/admin/knowledge')
    expect(wrapper.find('h1').text()).toBe('Knowledge for the assistant')

    await wrapper.get('li button').trigger('click')
    expect((wrapper.get('#doc-body').element as HTMLTextAreaElement).value).toContain('free on Sundays')
    const approve = wrapper.findAll('button').find((b) => b.text() === 'Approve')!
    await approve.trigger('click')
    await flushPromises()
    expect(knowledgeApi.act).toHaveBeenCalledWith('d1', 'approve')
    expect(wrapper.text()).toContain('Searchable in 1 part')
    expect(wrapper.text()).toContain('visitors can now get answers from it')

    await wrapper.get('input[aria-label="Question"]').setValue('car park')
    await wrapper.findAll('form')[1]!.trigger('submit')
    await flushPromises()
    expect(knowledgeApi.search).toHaveBeenCalledWith('car park', 'sq')
    expect(wrapper.text()).toContain('Practical tips: Parking')
    expect(wrapper.text()).toContain('3.21')
  })

  it('creates a draft from an imported file', async () => {
    vi.mocked(adminApi.me).mockResolvedValue(session(['places.edit']))
    vi.mocked(adminPlacesApi.list).mockResolvedValue({ items: [], total: 0, page: 1, size: 100, pages: 0 })
    vi.mocked(knowledgeApi.list).mockResolvedValue([])
    vi.mocked(knowledgeApi.extract).mockResolvedValue({
      text: 'Imported text that is long enough.',
      pages: 1,
      warnings: [],
    })
    vi.mocked(knowledgeApi.create).mockResolvedValue(doc({ title: 'leaflet' }))
    const { wrapper } = await render('/admin/knowledge')
    await wrapper
      .findAll('button')
      .find((b) => b.text().includes('New document'))!
      .trigger('click')

    const file = new File(['x'], 'leaflet.pdf', { type: 'application/pdf' })
    const input = wrapper.get('input[type="file"]')
    Object.defineProperty(input.element, 'files', { value: [file] })
    await input.trigger('change')
    await flushPromises()
    expect(wrapper.text()).toContain('Read it through and correct it before saving')
    await wrapper
      .findAll('input')
      .find((i) => i.attributes('maxlength') === '300')!
      .setValue('Tourism office leaflet')
    await wrapper.findAll('form')[0]!.trigger('submit')
    await flushPromises()
    expect(knowledgeApi.create).toHaveBeenCalledWith({
      title: 'leaflet',
      locale: 'sq',
      body: 'Imported text that is long enough.',
      source_label: 'Tourism office leaflet',
      source_url: null,
      place_id: null,
      section: null,
      series_slug: null,
      source_pages: null,
      rights_note: null,
      highlights: [],
      sort_order: 0,
    })
    expect(wrapper.text()).toContain('Saved.')
  })

  it('is closed to staff without content or AI rights', async () => {
    vi.mocked(adminApi.me).mockResolvedValue(session(['qr.manage']))
    const { router } = await render('/admin/knowledge')
    expect(router.currentRoute.value.name).toBe('admin-forbidden')
  })
})
