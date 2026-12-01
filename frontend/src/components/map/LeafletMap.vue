<script setup lang="ts">
/**
 * Thin wrapper around Leaflet: basemap, one marker per place, the visitor's position.
 * All state (filters, selection, location) lives in the page; this component only draws it and reports clicks.
 * Leaflet and its CSS are imported here, so they load only with the map page.
 */
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { basemapConfig, DEFAULT_CENTER, DEFAULT_ZOOM } from '@/map/config'
import { addLocalBasemap, TileFallback } from '@/map/localBasemap'
import { boundsOf, type LatLng } from '@/map/geo'
import type { MapMarker } from '@/types/api'

const props = defineProps<{
  markers: MapMarker[]
  selected: string | null
  user: LatLng | null
  label: string
  youAreHere: string
  picker?: boolean
  point?: LatLng | null
  pickerLabel?: string
  /** Walking routes along mapped ways, (lat, lng) pairs; never straight lines between stops. */
  paths?: [number, number][][]
  /** Zoom to each new set of paths (navigation) instead of the markers. */
  fitPaths?: boolean
}>()
const emit = defineEmits<{ select: [slug: string]; point: [value: LatLng] }>()

const container = ref<HTMLElement | null>(null)
let map: L.Map | null = null
let markerLayer: L.LayerGroup | null = null
let pickerMarker: L.Marker | null = null
let userLayer: L.LayerGroup | null = null
let pathLayer: L.LayerGroup | null = null
let tiles: L.TileLayer | null = null
let usingLocal = false
/** Switch to the local extracts (once). Exposed to the page as `basemap` for the disclosure chip and tests. */
const basemap = ref<'online' | 'local'>('online')
function useLocalBasemap() {
  if (!map || usingLocal) return
  usingLocal = true
  basemap.value = 'local'
  if (tiles) {
    map.removeLayer(tiles)
    tiles = null
  }
  void addLocalBasemap(map)
}
const leafletMarkers = new Map<string, L.Marker>()

function pin(marker: MapMarker, selected: boolean): L.DivIcon {
  const classes = [
    'map-pin',
    selected ? 'is-selected' : '',
    marker.is_demo ? 'is-demo' : '',
    marker.kind === 'business' ? 'is-business' : '',
  ].join(' ')
  return L.divIcon({
    className: 'map-pin-wrapper',
    html: `<span class="${classes}"></span>`, // no user-provided text in HTML
    iconSize: [30, 40],
    iconAnchor: [15, 40],
  })
}

function drawMarkers() {
  if (!map || !markerLayer) return
  const focused = [...leafletMarkers.entries()].find(
    ([, marker]) => marker.getElement() === document.activeElement,
  )?.[0]
  markerLayer.clearLayers()
  leafletMarkers.clear()
  for (const marker of props.markers) {
    const isSelected = marker.slug === props.selected
    const leaflet = L.marker([marker.latitude, marker.longitude], {
      icon: pin(marker, isSelected),
      title: marker.name,
      keyboard: true,
      riseOnHover: true,
      zIndexOffset: isSelected ? 1000 : 0,
    })
    leaflet.on('click', () => emit('select', marker.slug))
    leaflet.on('add', () => {
      const el = leaflet.getElement()
      el?.setAttribute('aria-label', marker.name)
      el?.setAttribute('aria-pressed', String(isSelected))
      el?.addEventListener('keydown', (event) => {
        if (event.key !== 'Enter' && event.key !== ' ') return
        event.preventDefault()
        event.stopPropagation()
        emit('select', marker.slug)
      })
    })
    leaflet.addTo(markerLayer)
    leafletMarkers.set(marker.slug, leaflet)
  }
  if (focused) leafletMarkers.get(focused)?.getElement()?.focus({ preventScroll: true })
}

function fitAll() {
  const bounds = boundsOf(props.markers)
  if (!map || !bounds) return
  map.fitBounds(bounds, { padding: [48, 48], maxZoom: 17, animate: !!container.value?.offsetParent })
}

/**
 * Centres the selected place in the part of the map the preview card does not cover:
 * above the bottom sheet on phones, to the right of the floating card on wider screens.
 */
function focusSelected(animate = true) {
  const marker = props.selected ? leafletMarkers.get(props.selected) : null
  if (!map || !marker) return
  // A hidden map (city view active) or the first view must not animate: Leaflet fails if the map is removed or
  // measured as 0×0 during an animation.
  const visible = !!container.value?.offsetParent
  const zoom = Math.max(map.getZoom(), 16)
  const size = map.getSize()
  const offset = size.x < 768 ? L.point(0, size.y * 0.25) : L.point(-Math.min(220, size.x * 0.2), 0)
  const center = map.unproject(map.project(marker.getLatLng(), zoom).add(offset), zoom)
  map.setView(center, zoom, {
    animate: animate && visible && !window.matchMedia?.('(prefers-reduced-motion: reduce)').matches,
  })
}

function drawUser() {
  if (!map || !userLayer) return
  userLayer.clearLayers()
  if (!props.user) return
  const point: L.LatLngExpression = [props.user.latitude, props.user.longitude]
  L.circleMarker(point, { radius: 9, color: '#ffffff', weight: 3, fillColor: '#1e5a66', fillOpacity: 1 })
    .bindTooltip(props.youAreHere)
    .addTo(userLayer)
  map.setView(point, Math.max(map.getZoom(), 15))
}

function emitPoint(position: L.LatLng) {
  const { lat, lng } = position.wrap()
  if (Math.abs(lat) <= 90)
    emit('point', { latitude: Number(lat.toFixed(6)), longitude: Number(lng.toFixed(6)) })
}

function drawPicker() {
  if (!map || !props.picker) return
  if (!props.point) {
    pickerMarker?.remove()
    pickerMarker = null
    return
  }
  const position = L.latLng(props.point.latitude, props.point.longitude)
  if (pickerMarker) pickerMarker.setLatLng(position)
  else {
    pickerMarker = L.marker(position, {
      icon: L.divIcon({
        className: 'map-pin-wrapper',
        html: '<span class="map-pin is-selected"></span>',
        iconSize: [30, 40],
        iconAnchor: [15, 40],
      }),
      draggable: true,
      title: props.pickerLabel,
      keyboard: true,
    }).addTo(map)
    pickerMarker.on('dragend', () => {
      if (pickerMarker) emitPoint(pickerMarker.getLatLng())
    })
  }
  if (!map.getBounds().contains(position)) map.panTo(position)
}

onMounted(() => {
  if (!container.value) return
  const basemap = basemapConfig()
  map = L.map(container.value, { zoomControl: false, attributionControl: true }).setView(
    DEFAULT_CENTER,
    DEFAULT_ZOOM,
  )
  L.control.zoom({ position: 'bottomright' }).addTo(map)
  map.attributionControl.setPrefix(false) // keep only the data provider's required attribution
  // Online tiles first; the local OpenStreetMap extracts take over automatically when the tiles cannot load
  // (no connection, blocked, or the connection drops). Offline-only builds use the local extracts directly.
  const offlineOnly =
    import.meta.env.VITE_MAP_LOCAL_EXTRACT === 'true' ||
    (import.meta.env.PROD && !import.meta.env.VITE_MAP_TILE_URL)
  if (offlineOnly || (typeof navigator !== 'undefined' && navigator.onLine === false)) useLocalBasemap()
  else {
    const fallback = new TileFallback()
    tiles = L.tileLayer(basemap.url, { attribution: basemap.attribution, maxZoom: basemap.maxZoom })
    tiles.on('tileload', () => fallback.load())
    tiles.on('tileerror', () => {
      if (fallback.error()) useLocalBasemap()
    })
    tiles.addTo(map)
    window.addEventListener('offline', useLocalBasemap)
  }
  pathLayer = L.layerGroup().addTo(map)
  markerLayer = L.layerGroup().addTo(map)
  userLayer = L.layerGroup().addTo(map)
  drawPaths()
  drawMarkers()
  if (props.picker) {
    map.on('click', (event: L.LeafletMouseEvent) => emitPoint(event.latlng))
    drawPicker()
  }
  if (props.selected) focusSelected(false)
  else fitAll()
})

watch(
  () => props.markers,
  () => {
    drawMarkers()
    if (props.selected && leafletMarkers.has(props.selected)) focusSelected()
    else fitAll()
  },
)
watch(
  () => props.selected,
  () => {
    drawMarkers()
    focusSelected()
  },
)
watch(() => props.user, drawUser)
watch(() => props.paths, drawPaths)

function drawPaths() {
  if (!pathLayer) return
  pathLayer.clearLayers()
  for (const line of props.paths ?? []) {
    if (line.length < 2) continue
    L.polyline(line, { color: '#fffaf1', weight: 8, opacity: 0.9, interactive: false }).addTo(pathLayer)
    L.polyline(line, {
      color: '#82252b',
      weight: 4,
      opacity: 0.9,
      interactive: false,
      className: 'sn-walk-route',
    }).addTo(pathLayer)
  }
  const points = (props.paths ?? []).flat()
  if (props.fitPaths && map && points.length > 1) {
    map.fitBounds(L.latLngBounds(points), { padding: [32, 32], maxZoom: 18 })
  }
}
watch(() => props.point, drawPicker)

/** The container may change size (view switch, orientation change); Leaflet must re-measure. */
function invalidate() {
  map?.invalidateSize()
}
defineExpose({ fitAll, invalidate, basemap })

onBeforeUnmount(() => {
  window.removeEventListener('offline', useLocalBasemap)
  map?.stop()
  map?.remove()
  map = null
})
</script>

<template>
  <div
    ref="container"
    role="region"
    :aria-label="label"
    class="size-full bg-limestone-deep"
    :data-basemap="basemap"
  />
</template>
