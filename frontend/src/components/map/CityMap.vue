<script lang="ts">
import type { JumpToOptions } from 'maplibre-gl'

let lastCityCamera: { path: string; options: JumpToOptions } | undefined
</script>

<script setup lang="ts">
/**
 * Immersive city map: MapLibre renders the local OSM extract (no external tiles) and a Three.js custom layer draws
 * the configured landmark model. This component only renders and reports; the page owns selection, filters and all
 * panels. Geometry is a stylised visualisation: footprints are mapped, heights are estimated (see SOURCE.txt), and
 * no roofs, textures or architectural details are invented.
 */
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import {
  Map as CityMap,
  LngLatBounds,
  MercatorCoordinate,
  NavigationControl,
  setWorkerUrl,
  Marker,
  type GeoJSONSource,
  type PaddingOptions,
} from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import * as THREE from 'three'
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js'
import { useLocaleRoute } from '@/composables/useLocaleRoute'
import { publicApi } from '@/services/publicApi'
import type { MapMarker, PlaceDetail } from '@/types/api'
import type { VisitorEvent } from '@/services/eventsApi'
import Model3DViewer from '@/components/place/Model3DViewer.vue'
import type { LandmarkPlacement } from '@/map/landmarkPlacements'
import { DEFAULT_CENTER } from '@/map/config'

const props = defineProps<{
  places: MapMarker[]
  placement?: LandmarkPlacement
  landmark?: MapMarker
  selected: boolean
  /** Selected place (any marker): highlighted, and the camera follows it. */
  selectedSlug?: string | null
  /** Upcoming/ongoing published events with venue coordinates (already limited by the parent). */
  events?: VisitorEvent[]
  selectedEvent?: string | null
  /** Space covered by the page's panel, so the camera centres the selection in the visible part. */
  padding?: Partial<PaddingOptions>
  /** Walking routes along mapped ways, (lat, lng) pairs; never straight lines between stops. */
  paths?: [number, number][][]
}>()
const emit = defineEmits<{
  select: [slug: string]
  selectEvent: [slug: string]
  fallback: []
  /** The configured landmark model loaded (null when it failed or is unavailable). */
  model: [detail: PlaceDetail | null]
  /** The map finished loading (street walking can start). */
  ready: []
}>()
const { locale } = useLocaleRoute()
const route = useRoute()
const host = ref<HTMLElement>()
const detail = ref<PlaceDetail>()
const inspect = ref(false)
const ready = ref(false)
let map: CityMap | undefined
let disposed = false
let sceneModel: THREE.Group | undefined
let renderer: THREE.WebGLRenderer | undefined
const placeButtons = new Map<string, HTMLButtonElement>()
const eventButtons = new Map<string, HTMLButtonElement>()
let mapMarkers: Marker[] = []
const reducedMotion = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? false

// Camera presets: a raised oblique view over the old town, then a closer, steeper view of a selection.
// Phones get a wider overview so the central sites fit on a narrow screen.
const narrow = () => (host.value?.clientWidth ?? 1024) < 640
const overviewCamera = () => ({ zoom: narrow() ? 16.05 : 16.7, pitch: narrow() ? 52 : 58, bearing: -18 })
const CLOSE = { zoom: 17.7, pitch: 60, bearing: -24 }
// Places outside the town (caves, parks, the canyon) are shown wider and steeper, so the terrain relief reads.
const LANDSCAPE = { zoom: 15.3, pitch: 64, bearing: -24 }
const inTown = (p: { longitude: number; latitude: number }) =>
  p.longitude > 20.405 && p.longitude < 20.455 && p.latitude > 42.37 && p.latitude < 42.395

function focusPoint(point?: { longitude: number; latitude: number }) {
  if (walking.value || !map) return
  const center: [number, number] = point
    ? [point.longitude, point.latitude]
    : [DEFAULT_CENTER[1], DEFAULT_CENTER[0]]
  const camera = {
    center,
    ...(point ? (inTown(point) ? CLOSE : LANDSCAPE) : overviewCamera()),
    padding: { top: 0, right: 0, bottom: 0, left: 0, ...props.padding },
    essential: false,
  }
  // Across the region (town to Kusar is 9 km) a short ease reads as a jump: fly instead, gently.
  const here = map.getCenter()
  const far = Math.hypot((center[0] - here.lng) * 82_000, (center[1] - here.lat) * 111_000) > 1500
  if (reducedMotion()) map.jumpTo(camera)
  else if (far) map.flyTo({ ...camera, speed: 0.7, curve: 1.3, maxDuration: 4500 })
  else map.easeTo({ ...camera, duration: 900 })
}
function overview() {
  focusPoint()
}
let pendingInspect = false
let requestModel: (() => void) | undefined
/** Opens the detailed viewer; if the landmark model is still loading, opens it as soon as it is ready. */
function openModel() {
  if (detail.value?.model_3d) inspect.value = true
  else {
    pendingInspect = true
    requestModel?.()
  }
}
// --- street-level walking (StreetWalk drives the camera through this small API) -----------------------------
const WALK_PITCH = 84 // looking almost straight ahead (90 would be the horizon exactly)
let beforeWalk: { camera: JumpToOptions; maxPitch: number; maxZoom: number; bounds: unknown } | undefined
const walking = ref(false)
function startWalk(): boolean {
  if (!map || !ready.value) return false
  beforeWalk = {
    camera: {
      center: map.getCenter(),
      zoom: map.getZoom(),
      pitch: map.getPitch(),
      bearing: map.getBearing(),
      padding: map.getPadding(),
    },
    maxPitch: map.getMaxPitch(),
    maxZoom: map.getMaxZoom(),
    bounds: map.getMaxBounds(),
  }
  // The eye-level camera looks far ahead of where it stands: lift the overview limits while walking.
  map.setMaxBounds(null)
  map.setMaxPitch(85)
  map.setMaxZoom(24)
  for (const handler of [
    map.dragPan,
    map.dragRotate,
    map.scrollZoom,
    map.touchZoomRotate,
    map.doubleClickZoom,
    map.keyboard,
  ])
    handler.disable()
  map.setPadding({ top: 0, right: 0, bottom: 0, left: 0 })
  host.value?.classList.add('sn-walking') // hides the zoom and compass buttons (they do nothing while walking)
  walking.value = true
  return true
}
/** Ground height in metres (Copernicus terrain, about 30 m detail); 0 until the terrain tile has loaded. */
function groundAt(lng: number, lat: number): number {
  return map?.queryTerrainElevation([lng, lat]) ?? 0
}
/** Puts the camera at eye height above the terrain at `position`, facing `heading`. */
function walkCamera(position: [number, number], heading: number, eyeHeight: number) {
  if (!map || !walking.value) return
  map.jumpTo(
    map.calculateCameraOptionsFromCameraLngLatAltRotation(
      [position[1], position[0]],
      groundAt(position[1], position[0]) + eyeHeight,
      heading,
      WALK_PITCH,
    ),
  )
}
function stopWalk() {
  if (!map || !beforeWalk) return
  for (const handler of [
    map.dragPan,
    map.dragRotate,
    map.scrollZoom,
    map.touchZoomRotate,
    map.doubleClickZoom,
    map.keyboard,
  ])
    handler.enable()
  map.setMaxZoom(beforeWalk.maxZoom)
  map.setMaxPitch(beforeWalk.maxPitch)
  map.jumpTo(beforeWalk.camera) // back to the view the visitor left
  map.setMaxBounds(beforeWalk.bounds as Parameters<CityMap['setMaxBounds']>[0])
  beforeWalk = undefined
  host.value?.classList.remove('sn-walking')
  walking.value = false
}
function center(): [number, number] | null {
  if (!map) return null
  const c = map.getCenter()
  return [c.lat, c.lng]
}
defineExpose({ overview, openModel, startWalk, walkCamera, stopWalk, center })

function heritageLike(place: MapMarker): boolean {
  return !!place.has_heritage || /heritage|museum|trashegim|muze/.test(place.category.slug)
}
function placesGeoJSON(): GeoJSON.FeatureCollection {
  return {
    type: 'FeatureCollection',
    features: props.places.map((p) => ({
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [p.longitude, p.latitude] },
      properties: { slug: p.slug, heritage: heritageLike(p) },
    })),
  }
}

function highlightMarkers() {
  for (const [slug, button] of placeButtons) {
    const on = slug === props.selectedSlug
    button.classList.toggle('is-selected', on)
    button.setAttribute('aria-pressed', String(on))
    button.parentElement?.style.setProperty('z-index', on ? '5' : '1')
  }
  for (const [slug, button] of eventButtons) {
    const on = slug === props.selectedEvent
    button.classList.toggle('is-selected', on)
    button.setAttribute('aria-pressed', String(on))
    button.parentElement?.style.setProperty('z-index', on ? '5' : '2')
  }
  if (map?.getLayer('selected-halo'))
    map.setFilter('selected-halo', ['==', ['get', 'slug'], props.selectedSlug ?? ''])
}
watch(
  () => props.selectedSlug,
  (slug) => {
    highlightMarkers()
    const marker = props.places.find((p) => p.slug === slug)
    if (marker) focusPoint(marker)
  },
)
watch(
  () => props.selectedEvent,
  (slug) => {
    highlightMarkers()
    const event = props.events?.find((e) => e.slug === slug)
    if (event) focusPoint(event)
  },
)

function release(model: THREE.Group) {
  const geometries = new Set<THREE.BufferGeometry>()
  const materials = new Set<THREE.Material>()
  const textures = new Set<THREE.Texture>()
  model.traverse((node) => {
    if (!(node instanceof THREE.Mesh)) return
    geometries.add(node.geometry)
    for (const material of [node.material].flat()) materials.add(material)
  })
  for (const material of materials) {
    for (const value of Object.values(material)) if (value instanceof THREE.Texture) textures.add(value)
    material.dispose()
  }
  for (const texture of textures) texture.dispose()
  for (const geometry of geometries) geometry.dispose()
}

async function loadLandmark(city: CityMap, marker: MapMarker) {
  try {
    const place = await publicApi.place(locale.value, marker.slug)
    const placement = props.placement
    if (disposed || !placement || !place.model_3d || place.model_3d.is_placeholder !== placement.placeholder)
      return emit('model', null)
    if (placement.placeholder ? !place.is_demo : place.model_3d.url !== placement.modelUrl)
      return emit('model', null)
    const [longitude, latitude] = placement.anchor ?? [marker.longitude, marker.latitude]
    if (
      ![longitude, latitude, placement.altitude, placement.heading, placement.metresPerUnit].every(
        Number.isFinite,
      ) ||
      Math.abs(longitude) > 180 ||
      Math.abs(latitude) > 85 ||
      placement.metresPerUnit <= 0
    ) {
      emit('model', null)
      return
    }
    const asset = await new GLTFLoader().loadAsync(place.model_3d.url)
    if (disposed) {
      release(asset.scene)
      return
    }
    detail.value = place
    emit('model', place)
    if (pendingInspect) inspect.value = true
    sceneModel = asset.scene
    const scene = new THREE.Scene()
    scene.add(asset.scene, new THREE.HemisphereLight(0xfff7e9, 0x99908a, 2))
    const light = new THREE.DirectionalLight(0xffffff, 2)
    light.position.set(5, 12, 8)
    scene.add(light)
    const camera = new THREE.Camera()
    let ground = Number.NaN
    let transform = new THREE.Matrix4()
    const settle = () => {
      const height = groundAt(longitude, latitude)
      if (Math.abs(height - ground) < 0.25) return
      ground = height
      const anchor = MercatorCoordinate.fromLngLat([longitude, latitude], height + placement.altitude)
      const unit = anchor.meterInMercatorCoordinateUnits() * placement.metresPerUnit
      transform = new THREE.Matrix4()
        .makeTranslation(anchor.x, anchor.y, anchor.z)
        .scale(new THREE.Vector3(unit, -unit, unit))
        .multiply(new THREE.Matrix4().makeRotationZ(-THREE.MathUtils.degToRad(placement.heading)))
        .multiply(new THREE.Matrix4().makeRotationX(Math.PI / 2))
    }
    settle()
    city.addLayer({
      id: 'landmark-model',
      type: 'custom',
      renderingMode: '3d',
      onAdd(map, gl) {
        renderer = new THREE.WebGLRenderer({ canvas: map.getCanvas(), context: gl as WebGL2RenderingContext })
        renderer.autoClear = false
      },
      render(_gl, frame) {
        settle()
        camera.projectionMatrix.fromArray(frame.defaultProjectionData.mainMatrix).multiply(transform)
        camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert()
        renderer!.resetState()
        renderer!.render(scene, camera)
      },
    })
    city.on('click', ({ point }) => {
      const canvas = city.getCanvas()
      const x = (point.x / canvas.clientWidth) * 2 - 1
      const y = 1 - (point.y / canvas.clientHeight) * 2
      const near = new THREE.Vector3(x, y, -1).unproject(camera)
      const far = new THREE.Vector3(x, y, 1).unproject(camera)
      const ray = new THREE.Raycaster(near, far.sub(near).normalize())
      if (ray.intersectObject(asset.scene, true).length) emit('select', marker.slug)
    })
    const highlight = () => {
      asset.scene.traverse((node) => {
        if (node instanceof THREE.Mesh && node.material instanceof THREE.MeshStandardMaterial)
          node.material.emissive.setHex(props.selected ? 0x552214 : 0)
      })
      city.triggerRepaint()
    }
    highlight()
    city.on(
      'remove',
      watch(() => props.selected, highlight),
    )
  } catch {
    if (!disposed) emit('model', null)
  }
}

const TERRAIN_SOURCE = {
  type: 'raster-dem' as const,
  tiles: [`${location.origin}/maps/terrain/{z}/{x}/{y}.png`],
  encoding: 'terrarium' as const,
  tileSize: 256,
  minzoom: 8,
  maxzoom: 13,
  // Tiles exist only here; the map never asks for anything outside (no 404s, no fallback to 2D).
  bounds: [20.35, 42.28, 20.61, 42.43] as [number, number, number, number],
  attribution:
    'Terrain: Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved',
}

const PIN_GLYPH =
  '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M3 21h18M5 21V10m14 11V10M2 10l10-6 10 6M9 21v-6h6v6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>'
const EVENT_GLYPH =
  '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><rect x="4" y="5" width="16" height="15" rx="2" fill="none" stroke="currentColor" stroke-width="2"/><path d="M8 3v4m8-4v4M4 10h16" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>'

function placeButton(place: MapMarker): HTMLButtonElement {
  const button = document.createElement('button')
  button.type = 'button'
  button.className =
    'sn-pin' + (heritageLike(place) ? ' is-heritage' : '') + (place.is_demo ? ' is-demo' : '')
  button.setAttribute('aria-label', place.name)
  button.innerHTML = `<span class="sn-pin-dot">${PIN_GLYPH}</span>`
  const label = document.createElement('span')
  label.className = 'sn-pin-label'
  label.textContent = place.name // text only: names never become HTML
  button.append(label)
  button.onclick = () => emit('select', place.slug)
  return button
}
function eventButton(event: VisitorEvent): HTMLButtonElement {
  const button = document.createElement('button')
  button.type = 'button'
  button.className = 'sn-pin is-event'
  button.setAttribute('aria-label', (locale.value === 'sq' ? 'Ngjarje: ' : 'Event: ') + event.title)
  button.innerHTML = `<span class="sn-pin-dot">${EVENT_GLYPH}</span>`
  const label = document.createElement('span')
  label.className = 'sn-pin-label'
  label.textContent = event.title.length > 30 ? event.title.slice(0, 29) + '…' : event.title
  button.append(label)
  button.onclick = () => emit('selectEvent', event.slug)
  return button
}

function drawMarkers() {
  if (!map) return
  for (const m of mapMarkers) m.remove()
  mapMarkers = []
  placeButtons.clear()
  eventButtons.clear()
  // Markers at the same spot (several sessions at one venue, an event at a place) fan out sideways so each
  // stays visible and tappable; the coordinates themselves are not changed.
  const seen = new Map<string, number>()
  const add = (button: HTMLButtonElement, point: { longitude: number; latitude: number }) => {
    const key = point.longitude.toFixed(4) + ',' + point.latitude.toFixed(4)
    const n = seen.get(key) ?? 0
    seen.set(key, n + 1)
    const offset: [number, number] = [n === 0 ? 0 : (n % 2 ? 1 : -1) * Math.ceil(n / 2) * 42, 0]
    mapMarkers.push(
      new Marker({ element: button, anchor: 'bottom', offset })
        .setLngLat([point.longitude, point.latitude])
        .addTo(map!),
    )
  }
  for (const place of props.places) {
    const button = placeButton(place)
    placeButtons.set(place.slug, button)
    add(button, place)
  }
  for (const event of props.events ?? []) {
    const button = eventButton(event)
    eventButtons.set(event.slug, button)
    add(button, event)
  }
  highlightMarkers()
}

onMounted(() => {
  const marker = props.landmark
  const initial = props.places.find((p) => p.slug === props.selectedSlug)
  const restored = lastCityCamera?.path === route.fullPath ? lastCityCamera.options : undefined
  try {
    setWorkerUrl(workerUrl)
    const city = new CityMap({
      container: host.value!,
      center: initial ? [initial.longitude, initial.latitude] : [DEFAULT_CENTER[1], DEFAULT_CENTER[0]],
      ...(initial ? (inTown(initial) ? CLOSE : LANDSCAPE) : overviewCamera()),
      maxPitch: 70,
      attributionControl: { compact: true },
      maxBounds: [
        [20.36, 42.29],
        [20.6, 42.42],
      ],
      style: {
        version: 8,
        light: { anchor: 'map', position: [1.35, 205, 38], color: '#fff3e2', intensity: 0.42 },
        sky: {
          'sky-color': '#cfe0e6',
          'horizon-color': '#f2e6d4',
          'fog-color': '#efe4d3',
          'sky-horizon-blend': 0.55,
          'horizon-fog-blend': 0.6,
          'fog-ground-blend': 0.88,
          'atmosphere-blend': 0.6,
        },
        sources: {
          city: {
            type: 'geojson',
            data: '/maps/gjakova-3d.geojson',
            attribution: '<a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a>',
          },
          // Copernicus DEM GLO-30 (about 30 m), tiled locally by infrastructure/maps/build_terrain_tiles.py.
          dem: { ...TERRAIN_SOURCE },
          'dem-shade': { ...TERRAIN_SOURCE },
          places: { type: 'geojson', data: placesGeoJSON() },
          'walk-route': { type: 'geojson', data: pathsGeoJSON() },
        },
        terrain: { source: 'dem', exaggeration: 1 },
        layers: [
          { id: 'land', type: 'background', paint: { 'background-color': '#eee4d4' } },
          {
            id: 'relief',
            type: 'hillshade',
            source: 'dem-shade',
            paint: {
              'hillshade-shadow-color': '#a8927a',
              'hillshade-highlight-color': '#fffaf1',
              'hillshade-accent-color': '#8c7560',
              'hillshade-exaggeration': 0.35,
            },
          },
          {
            id: 'forest',
            type: 'fill',
            source: 'city',
            filter: ['==', 'kind', 'forest'],
            paint: { 'fill-color': '#9fbb85', 'fill-opacity': 0.75 },
          },
          {
            id: 'water',
            type: 'fill',
            source: 'city',
            filter: ['==', 'kind', 'water'],
            paint: { 'fill-color': '#a9cfd4', 'fill-outline-color': '#6fa9b2' },
          },
          {
            id: 'stream',
            type: 'line',
            source: 'city',
            filter: ['==', 'kind', 'stream'],
            layout: { 'line-cap': 'round', 'line-join': 'round' },
            paint: {
              'line-color': '#8fbcc2',
              'line-width': ['interpolate', ['linear'], ['zoom'], 13, 0.8, 19, 6],
            },
          },
          {
            id: 'parks',
            type: 'fill',
            source: 'city',
            filter: ['==', 'kind', 'park'],
            paint: { 'fill-color': '#bfd2a6', 'fill-outline-color': '#a3bb87' },
          },
          {
            id: 'river-bank',
            type: 'line',
            source: 'city',
            filter: ['==', 'kind', 'river'],
            layout: { 'line-cap': 'round', 'line-join': 'round' },
            paint: {
              'line-color': '#b9d6cf',
              'line-width': ['interpolate', ['exponential', 1.6], ['zoom'], 15, 7, 19, 46],
              'line-blur': 2,
            },
          },
          {
            id: 'river',
            type: 'line',
            source: 'city',
            filter: ['==', 'kind', 'river'],
            layout: { 'line-cap': 'round', 'line-join': 'round' },
            paint: {
              'line-color': '#6fa9b2',
              'line-width': ['interpolate', ['exponential', 1.6], ['zoom'], 15, 3.5, 19, 28],
            },
          },
          // Heritage places get a soft warm glow on the ground; it marks published places, not a mapped zone.
          {
            id: 'heritage-glow',
            type: 'circle',
            source: 'places',
            filter: ['==', ['get', 'heritage'], true],
            paint: {
              'circle-color': '#d39a52',
              'circle-opacity': 0.26,
              'circle-blur': 0.9,
              'circle-radius': ['interpolate', ['exponential', 2], ['zoom'], 15, 14, 19, 190],
              'circle-pitch-alignment': 'map',
            },
          },
          {
            id: 'street-casing',
            type: 'line',
            source: 'city',
            filter: [
              'all',
              ['==', ['get', 'kind'], 'street'],
              ['!', ['in', ['get', 'road'], ['literal', ['footway', 'path', 'steps']]]],
            ],
            layout: { 'line-cap': 'round', 'line-join': 'round' },
            paint: {
              'line-color': '#d8c6ae',
              'line-width': [
                'interpolate',
                ['exponential', 1.5],
                ['zoom'],
                15,
                ['match', ['get', 'road'], ['secondary', 'tertiary'], 3.2, 1.8],
                19,
                [
                  'match',
                  ['get', 'road'],
                  ['secondary', 'tertiary'],
                  20,
                  ['pedestrian', 'living_street'],
                  14,
                  11,
                ],
              ],
            },
          },
          {
            id: 'streets',
            type: 'line',
            source: 'city',
            filter: [
              'all',
              ['==', ['get', 'kind'], 'street'],
              ['!', ['in', ['get', 'road'], ['literal', ['footway', 'path', 'steps']]]],
            ],
            layout: { 'line-cap': 'round', 'line-join': 'round' },
            paint: {
              // Pedestrian streets (the bazaar lanes) read as warm paving; roads stay light.
              'line-color': ['match', ['get', 'road'], ['pedestrian', 'living_street'], '#f3dfc0', '#fffaf1'],
              'line-width': [
                'interpolate',
                ['exponential', 1.5],
                ['zoom'],
                15,
                ['match', ['get', 'road'], ['secondary', 'tertiary'], 2.2, 1],
                19,
                [
                  'match',
                  ['get', 'road'],
                  ['secondary', 'tertiary'],
                  16,
                  ['pedestrian', 'living_street'],
                  11,
                  8,
                ],
              ],
            },
          },
          {
            id: 'footpaths',
            type: 'line',
            source: 'city',
            filter: ['in', ['get', 'road'], ['literal', ['footway', 'path', 'steps']]],
            layout: { 'line-cap': 'round' },
            paint: {
              'line-color': '#b88f63',
              'line-width': ['interpolate', ['linear'], ['zoom'], 15, 0.6, 19, 2.4],
              'line-dasharray': [2, 1.6],
            },
          },
          {
            id: 'footprints',
            type: 'fill',
            source: 'city',
            filter: ['==', 'kind', 'building'],
            paint: { 'fill-color': '#d9c4a8', 'fill-outline-color': '#b99c80' },
          },
          {
            id: 'heights',
            type: 'fill-extrusion',
            source: 'city',
            filter: ['==', 'kind', 'building'],
            minzoom: 15.2,
            paint: {
              'fill-extrusion-height': [
                'interpolate',
                ['linear'],
                ['zoom'],
                15.2,
                0,
                15.8,
                ['coalesce', ['get', 'height'], ['*', ['coalesce', ['get', 'levels'], 2], 3]],
              ],
              // Warm limestone-to-terracotta ramp by estimated height. Buildings with mapped floor counts are
              // slightly more saturated, so the data quality stays visible instead of being hidden by styling.
              'fill-extrusion-color': [
                'case',
                ['has', 'levels'],
                [
                  'interpolate',
                  ['linear'],
                  ['*', ['get', 'levels'], 3],
                  3,
                  '#dcb98f',
                  9,
                  '#c99668',
                  18,
                  '#b47a52',
                ],
                '#e3cfb3',
              ],
              'fill-extrusion-opacity': 0.94,
              'fill-extrusion-vertical-gradient': true,
            },
          },
          {
            id: 'walk-route-casing',
            type: 'line',
            source: 'walk-route',
            layout: { 'line-cap': 'round', 'line-join': 'round' },
            paint: {
              'line-color': '#fffaf1',
              'line-width': ['interpolate', ['exponential', 1.6], ['zoom'], 15, 5, 19, 22],
            },
          },
          {
            id: 'walk-route',
            type: 'line',
            source: 'walk-route',
            layout: { 'line-cap': 'round', 'line-join': 'round' },
            paint: {
              'line-color': '#82252b',
              'line-width': ['interpolate', ['exponential', 1.6], ['zoom'], 15, 2.5, 19, 11],
            },
          },
          {
            id: 'selected-halo',
            type: 'circle',
            source: 'places',
            filter: ['==', ['get', 'slug'], props.selectedSlug ?? ''],
            paint: {
              'circle-color': 'rgba(130, 37, 43, 0.12)',
              'circle-stroke-color': '#82252b',
              'circle-stroke-width': 2,
              'circle-radius': ['interpolate', ['exponential', 2], ['zoom'], 15, 10, 19, 120],
              'circle-pitch-alignment': 'map',
            },
          },
        ],
      },
    })
    map = city
    drawMarkers()
    city.addControl(new NavigationControl({ visualizePitch: true }), 'bottom-right')
    const labels = () => host.value?.classList.toggle('sn-labels', city.getZoom() >= 17.6)
    city.on('zoom', labels)
    city.once('load', () => {
      // Credits (OpenStreetMap, Copernicus terrain) stay one click away behind the ⓘ button.
      host.value?.querySelector('.maplibregl-ctrl-attrib')?.classList.remove('maplibregl-compact-show')
      ready.value = true
      emit('ready')
      labels()
      if (restored) city.jumpTo(restored)
      else if (initial) focusPoint(initial)
      let requested = false
      requestModel = () => {
        if (!marker || requested) return
        requested = true
        void loadLandmark(city, marker)
      }
      function loadVisibleModel() {
        if (!marker || city.getZoom() < 16 || !city.getBounds().contains([marker.longitude, marker.latitude]))
          return
        requestModel?.()
      }
      loadVisibleModel()
      city.on('moveend', loadVisibleModel)
      city.on('moveend', () => {
        if (walking.value || route.name !== 'map' || route.query.view !== 'city') return
        lastCityCamera = {
          path: route.fullPath,
          options: {
            center: city.getCenter(),
            pitch: city.getPitch(),
            bearing: city.getBearing(),
            zoom: city.getZoom(),
            padding: city.getPadding(),
          },
        }
      })
    })
    city.on('webglcontextlost', () => emit('fallback'))
    city.on('error', (event) => {
      console.warn('City map source error', event.error.message)
      if (!disposed) emit('fallback')
    })
  } catch (error) {
    console.warn('City map unavailable', error)
    emit('fallback')
  }
})
function pathsGeoJSON(): GeoJSON.FeatureCollection {
  return {
    type: 'FeatureCollection',
    features: (props.paths ?? [])
      .filter((line) => line.length > 1)
      .map((line) => ({
        type: 'Feature',
        properties: {},
        geometry: { type: 'LineString', coordinates: line.map(([lat, lng]) => [lng, lat]) },
      })),
  }
}
watch(
  () => props.paths,
  (paths, before) => {
    ;(map?.getSource('walk-route') as GeoJSONSource | undefined)?.setData(pathsGeoJSON())
    // A newly opened tour route is framed beside the panel (not when a stop is selected or while walking).
    const points = (paths ?? []).flat()
    if (!map || walking.value || props.selectedSlug || points.length < 2 || (before ?? []).length) return
    const bounds = new LngLatBounds()
    for (const [lat, lng] of points) bounds.extend([lng, lat])
    map.fitBounds(bounds, {
      padding: { top: 90, right: 70, bottom: 70, left: 40, ...addPadding(props.padding) },
      pitch: 55,
      bearing: map.getBearing(),
      maxZoom: 17.6,
      duration: reducedMotion() ? 0 : 900,
      essential: false,
    })
  },
)
function addPadding(extra?: Partial<PaddingOptions>): Partial<PaddingOptions> {
  if (!extra) return {}
  return Object.fromEntries(
    Object.entries(extra).map(([k, v]) => [k, (v ?? 0) + (k === 'left' ? 40 : k === 'bottom' ? 70 : 0)]),
  )
}
watch([() => props.places, () => props.events], () => {
  ;(map?.getSource('places') as GeoJSONSource | undefined)?.setData(placesGeoJSON())
  drawMarkers()
})
onBeforeUnmount(() => {
  disposed = true
  map?.remove()
  if (sceneModel) release(sceneModel)
  renderer?.dispose()
})
</script>

<template>
  <div ref="host" class="sn-city absolute inset-0" :aria-busy="!ready" />
  <p
    v-if="!ready"
    class="pointer-events-none absolute inset-x-0 top-1/2 mx-auto w-fit rounded-full bg-white/90 px-4 py-2 text-sm shadow"
    role="status"
  >
    {{ locale === 'sq' ? 'Duke ngarkuar hartën…' : 'Loading map…' }}
  </p>
  <div
    v-if="inspect && detail?.model_3d"
    class="absolute inset-0 z-[1300] overflow-auto bg-white p-4"
    role="dialog"
    aria-modal="true"
    :aria-label="detail.name"
    @keydown.esc="inspect = false"
  >
    <button class="mb-2 min-h-11 font-semibold text-erenik underline" @click="inspect = false">
      {{ locale === 'sq' ? 'Kthehu te harta' : 'Back to city map' }}
    </button>
    <Model3DViewer :model="detail.model_3d" :poster="detail.image" :place-name="detail.name" />
  </div>
</template>

<style>
/* MapLibre's stylesheet makes its container position: relative; the city map fills the stage instead. */
.sn-city.maplibregl-map {
  position: absolute;
  inset: 0;
}
/* Markers are created outside Vue templates, so these styles are global but prefixed. */
.sn-pin {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.25rem;
  background: none;
  border: 0;
  padding: 0;
  cursor: pointer;
  font-family: var(--font-sans);
}
.sn-pin-dot {
  display: grid;
  place-items: center;
  width: 2.25rem;
  height: 2.25rem;
  border-radius: 999px 999px 999px 0.35rem;
  transform: rotate(-45deg);
  background: var(--color-erenik);
  color: #fff;
  border: 2px solid #fff;
  box-shadow: 0 6px 16px rgb(56 31 21 / 0.28);
  transition: transform 0.2s ease;
}
.sn-pin-dot svg {
  width: 1.05rem;
  height: 1.05rem;
  transform: rotate(45deg);
}
.sn-pin.is-heritage .sn-pin-dot {
  background: #6e2a1f;
  box-shadow:
    0 0 0 4px rgb(211 154 82 / 0.45),
    0 6px 16px rgb(56 31 21 / 0.28);
}
.sn-pin.is-demo .sn-pin-dot {
  background: #8a7a70;
}
.sn-pin.is-event .sn-pin-dot {
  background: var(--color-ochre);
  border-radius: 0.45rem;
  border-style: dashed;
}
.sn-pin-label {
  order: -1;
  max-width: 11rem;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  border-radius: 999px;
  background: rgb(255 255 255 / 0.95);
  color: var(--color-walnut);
  padding: 0.2rem 0.6rem;
  font-size: 0.8rem;
  font-weight: 700;
  box-shadow: 0 2px 8px rgb(56 31 21 / 0.18);
  opacity: 0;
  transform: translateY(4px);
  transition:
    opacity 0.15s ease,
    transform 0.15s ease;
  pointer-events: none;
}
.sn-pin:hover .sn-pin-label,
.sn-pin:focus-visible .sn-pin-label,
.sn-pin.is-selected .sn-pin-label,
.sn-labels .sn-pin.is-heritage .sn-pin-label {
  opacity: 1;
  transform: none;
}
.sn-pin.is-selected .sn-pin-dot {
  transform: rotate(-45deg) scale(1.22);
  background: var(--color-erenik);
  box-shadow:
    0 0 0 5px rgb(130 37 43 / 0.25),
    0 8px 20px rgb(56 31 21 / 0.35);
}
.sn-pin.is-event.is-selected .sn-pin-dot {
  background: var(--color-ochre);
}
.sn-pin:focus-visible {
  outline: none;
}
.sn-pin:focus-visible .sn-pin-dot {
  outline: 3px solid var(--sn-focus);
  outline-offset: 3px;
}
.sn-city .maplibregl-ctrl-group {
  border-radius: 0.75rem;
  box-shadow: 0 2px 10px rgb(56 31 21 / 0.15);
}
.sn-city.sn-walking .maplibregl-ctrl-group {
  display: none;
}
@media (prefers-reduced-motion: reduce) {
  .sn-pin-dot,
  .sn-pin-label {
    transition: none;
  }
}
</style>
