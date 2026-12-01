import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ModelManager from '@/components/admin/ModelManager.vue'
import { i18n, setLocale } from '@/i18n'
import { adminPlacesApi } from '@/services/adminPlacesApi'
import type { MediaAdmin, Model3DOut, PlaceAdminDetail } from '@/types/api'
import Model3DViewer from './Model3DViewer.vue'
import { formatBytes, loadModelViewer, prefersReducedMotion, supportsWebGL } from './modelViewer'

vi.mock('./modelViewer', async (original) => {
  const real = await original<typeof import('./modelViewer')>()
  return { ...real, loadModelViewer: vi.fn(), supportsWebGL: vi.fn(), prefersReducedMotion: vi.fn() }
})
vi.mock('@/services/adminPlacesApi', () => ({
  adminPlacesApi: { uploadModel: vi.fn(), updateMedia: vi.fn(), deleteMedia: vi.fn() },
}))

const model: Model3DOut = {
  url: '/media/places/p/m/model.glb',
  size_bytes: 2_516_582,
  alt: 'Stone bridge with one arch',
  caption: 'Survey 2026',
  credit: 'Municipality',
  is_placeholder: false,
}

function mountViewer(extra: Partial<Model3DOut> = {}) {
  return mount(Model3DViewer, {
    props: { model: { ...model, ...extra }, poster: null, placeName: 'Old Bridge' },
    global: {
      plugins: [i18n],
      config: { compilerOptions: { isCustomElement: (tag: string) => tag === 'model-viewer' } },
    },
  })
}

beforeEach(() => {
  vi.clearAllMocks()
  setLocale('en')
  vi.mocked(supportsWebGL).mockReturnValue(true)
  vi.mocked(prefersReducedMotion).mockReturnValue(false)
  vi.mocked(loadModelViewer).mockResolvedValue(undefined)
})

describe('formatBytes', () => {
  it('shows a size people can judge before downloading', () => {
    expect(formatBytes(49_580, 'en')).toBe('48 KB')
    expect(formatBytes(2_516_582, 'en')).toBe('2.4 MB')
    expect(formatBytes(300, 'en')).toBe('1 KB')
  })
})

describe('3D viewer', () => {
  it('loads nothing until the visitor asks, and says how big the model is', () => {
    const wrapper = mountViewer()
    expect(wrapper.find('model-viewer').exists()).toBe(false)
    expect(loadModelViewer).not.toHaveBeenCalled()
    expect(wrapper.get('button').text()).toBe('View in 3D (2.4 MB)')
    expect(wrapper.text()).toContain('Survey 2026')
    expect(wrapper.text()).toContain('Model: Municipality')
  })

  it('renders an accessible, rotatable model on request', async () => {
    const wrapper = mountViewer()
    await wrapper.get('button').trigger('click')
    await flushPromises()
    const viewer = wrapper.get('model-viewer')
    const element = viewer.element as HTMLElement & { src?: string; alt?: string }
    expect(element.src ?? viewer.attributes('src')).toBe(model.url)
    expect(element.alt ?? viewer.attributes('alt')).toBe('Stone bridge with one arch')
    expect(viewer.attributes()).toHaveProperty('camera-controls')
    expect(viewer.attributes()).toHaveProperty('auto-rotate')
    expect(wrapper.text()).toContain('arrow keys to turn it and Page Up / Page Down to zoom')
  })

  it('does not rotate on its own for people who prefer reduced motion', async () => {
    vi.mocked(prefersReducedMotion).mockReturnValue(true)
    const wrapper = mountViewer()
    await wrapper.get('button').trigger('click')
    await flushPromises()
    expect(wrapper.get('model-viewer').attributes()).not.toHaveProperty('auto-rotate')
  })

  it('falls back to text on devices without WebGL', async () => {
    vi.mocked(supportsWebGL).mockReturnValue(false)
    const wrapper = mountViewer()
    await wrapper.get('button').trigger('click')
    expect(loadModelViewer).not.toHaveBeenCalled()
    expect(wrapper.get('[role="alert"]').text()).toContain('This device cannot show 3D models')
  })

  it('offers a retry when loading fails', async () => {
    vi.mocked(loadModelViewer).mockRejectedValueOnce(new Error('offline'))
    const wrapper = mountViewer()
    await wrapper.get('button').trigger('click')
    await flushPromises()
    expect(wrapper.get('[role="alert"]').text()).toContain('could not be loaded')
    await wrapper.get('[role="alert"] button').trigger('click')
    await flushPromises()
    expect(wrapper.find('model-viewer').exists()).toBe(true)
  })

  it('switches to the error state when the model file fails', async () => {
    const wrapper = mountViewer()
    await wrapper.get('button').trigger('click')
    await flushPromises()
    await wrapper.get('model-viewer').trigger('error')
    expect(wrapper.find('model-viewer').exists()).toBe(false)
    expect(wrapper.get('[role="alert"]').text()).toContain('could not be loaded')
  })

  it('labels a placeholder clearly and uses a fallback description', () => {
    const wrapper = mountViewer({ is_placeholder: true, alt: '' })
    expect(wrapper.get('[role="note"]').text()).toContain('Sample 3D model for demonstration')
  })
})

describe('admin model manager', () => {
  const detail = {} as PlaceAdminDetail
  const existing: MediaAdmin = {
    id: 'm1',
    kind: 'model_3d',
    urls: { model: '/media/x/model.glb' },
    size_bytes: 49_580,
    width: null,
    height: null,
    is_primary: false,
    sort_order: 0,
    alt_text: { en: 'Bridge' },
    caption: {},
    credit: null,
    license: null,
    rights_confirmed: false,
    original_filename: 'bridge.glb',
    is_demo: true,
  }

  it('uploads a .glb with descriptions and rights', async () => {
    vi.mocked(adminPlacesApi.uploadModel).mockResolvedValue(detail)
    const wrapper = mount(ModelManager, {
      props: { placeId: 'p1', model: null, editable: true },
      global: { plugins: [i18n] },
    })
    expect(wrapper.text()).toContain('Draco, meshopt and Basis compression are not accepted')
    const file = new File([new Uint8Array([1, 2, 3])], 'bridge.glb', { type: 'model/gltf-binary' })
    const input = wrapper.get('input[type="file"]')
    Object.defineProperty(input.element, 'files', { value: [file] })
    await input.trigger('change')
    await wrapper.get('input[type="checkbox"]').setValue(true)
    await wrapper.findAll('input[lang="en"]')[0]!.setValue('Stone bridge')
    await wrapper.get('form').trigger('submit')
    await flushPromises()
    expect(adminPlacesApi.uploadModel).toHaveBeenCalledWith('p1', {
      file,
      rightsConfirmed: true,
      alt: { sq: '', en: 'Stone bridge' },
      caption: { sq: '', en: '' },
      credit: '',
      license: '',
    })
    expect(wrapper.emitted('updated')).toEqual([[detail]])
  })

  it('shows the current model, its size and that it is hidden until rights are confirmed', () => {
    const wrapper = mount(ModelManager, {
      props: { placeId: 'p1', model: existing, editable: true },
      global: { plugins: [i18n] },
    })
    expect(wrapper.text()).toContain('bridge.glb')
    expect(wrapper.text()).toContain('48 KB')
    expect(wrapper.text()).toContain('Hidden from visitors until rights are confirmed')
    expect(wrapper.text()).toContain('Demo data')
  })
})
