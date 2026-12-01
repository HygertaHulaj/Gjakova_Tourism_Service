/** Street walk overlay: camera at eye height, modes, keyboard, nearby landmark, exit restores the map. */
import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { i18n, setLocale } from '@/i18n'
import { routes } from '@/router'
import type { NetworkData } from '@/map/walkEngine'
import type { LatLngPair } from '@/services/routesApi'
import type { MapMarker } from '@/types/api'
import StreetWalk from './StreetWalk.vue'

const C: LatLngPair = [42.38, 20.43]
const dLat = 100 / 111_320
const network: NetworkData = {
  attribution: '© OpenStreetMap contributors',
  bbox: null,
  nodes: [C, [C[0] + dLat, C[1]]],
  edges: [[0, 1, 0]],
  ways: [{ name: 'Rruga e Ismail Qemalit', highway: 'pedestrian', steps: false }],
}
const marker = {
  slug: 'kulla-e-sahatit',
  name: 'Clock Tower',
  latitude: C[0] + 0.0001,
  longitude: C[1],
  has_heritage: true,
} as MapMarker

let frames: FrameRequestCallback[] = []
let now = 0
function advance(ms: number) {
  for (let t = 0; t < ms; t += 50) {
    now += 50
    const run = frames
    frames = []
    run.forEach((cb) => cb(now))
  }
}

async function setup(guided: LatLngPair[][] = []) {
  const camera = {
    startWalk: vi.fn(() => true),
    walkCamera: vi.fn(),
    stopWalk: vi.fn(),
    center: vi.fn(() => C),
  }
  const router = createRouter({ history: createMemoryHistory(), routes })
  await router.push('/en/map')
  const wrapper = mount(StreetWalk, {
    props: {
      camera,
      network,
      places: [marker],
      guided,
      guidedTitle: 'City Tour',
      fullscreen: false,
      heading: 0,
    },
    global: { plugins: [i18n, router] },
    attachTo: document.body,
  })
  return { wrapper, camera }
}
const key = (type: 'keydown' | 'keyup', k: string) =>
  window.dispatchEvent(new KeyboardEvent(type, { key: k }))

beforeEach(() => {
  setLocale('en')
  frames = []
  now = 0
  vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => frames.push(cb))
  vi.stubGlobal('cancelAnimationFrame', () => {})
})
afterEach(() => vi.unstubAllGlobals())

describe('street walk', () => {
  it('puts the camera at eye height on the mapped street and walks with the keyboard', async () => {
    const { wrapper, camera } = await setup()
    await flushPromises()
    expect(camera.startWalk).toHaveBeenCalledOnce()
    const [first, heading, eye] = camera.walkCamera.mock.calls.at(-1)!
    expect(eye).toBe(1.7)
    expect(first).toEqual(C)
    expect(Math.round(heading)).toBe(0)
    expect(wrapper.get('[data-testid="walk-status"]').text()).toBe('Rruga e Ismail Qemalit')
    expect(wrapper.get('[role="radio"][aria-checked="true"]').text()).toBe('Free walk')
    expect(wrapper.find('[data-testid="walk-play"]').exists()).toBe(false) // no route without an open tour

    key('keydown', 'ArrowUp')
    advance(2000)
    key('keyup', 'ArrowUp')
    const [moved] = camera.walkCamera.mock.calls.at(-1)!
    expect((moved[0] - C[0]) * 111_320).toBeCloseTo(2.8, 0) // 1.4 m/s for 2 s, north along the street
    await flushPromises()
    expect(wrapper.get('[data-testid="walk-nearby"]').text()).toContain('Clock Tower')
    expect(wrapper.get('[data-testid="walk-nearby"] a').attributes('href')).toBe(
      '/en/places/kulla-e-sahatit/heritage',
    )

    // Walking past the end of the mapped street stops there and says so.
    await wrapper.get('[data-testid="walk-speed"]').setValue('fast')
    key('keydown', 'ArrowUp')
    advance(40_000)
    key('keyup', 'ArrowUp')
    await flushPromises()
    expect(wrapper.get('[data-testid="walk-status"]').text()).toContain('No mapped street in this direction')
    const [end] = camera.walkCamera.mock.calls.at(-1)!
    expect(end[0]).toBeCloseTo(C[0] + dLat, 6) // never beyond the mapped way

    key('keydown', 'Escape')
    expect(wrapper.emitted('exit')).toHaveLength(1)
    wrapper.unmount()
    expect(camera.stopWalk).toHaveBeenCalledOnce()
  })

  it('walks the tour route with play and pause', async () => {
    const { wrapper, camera } = await setup([[C, [C[0] + dLat, C[1]]]])
    await flushPromises()
    expect(wrapper.get('[role="radio"][aria-checked="true"]').text()).toBe('Tour route')
    expect(wrapper.text()).toContain('Following the walking route of City Tour')
    expect(wrapper.text()).toContain('Copernicus 30 m terrain model')
    await wrapper.get('[data-testid="walk-play"]').trigger('click')
    advance(5000)
    await flushPromises()
    expect(wrapper.get('[data-testid="walk-status"]').text()).toBe('7 m of 100 m along the tour route')
    await wrapper.get('[data-testid="walk-play"]').trigger('click')
    const calls = camera.walkCamera.mock.calls.length
    advance(2000)
    expect(camera.walkCamera.mock.calls.length).toBe(calls) // paused: the camera stays put
    wrapper.unmount()
  })
})
