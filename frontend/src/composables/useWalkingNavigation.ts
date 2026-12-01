/**
 * Physical walking navigation: follows the visitor's real position (browser geolocation, only after they press
 * start) along a route on mapped pedestrian ways, announces the next manoeuvre, notices when they leave the route
 * and asks for a new one, and detects arrival. Positions stay in memory on this device; nothing is stored or sent
 * except the start and end points of each route request.
 *
 * This is separate from the virtual tour (useTourProgress), which moves through the stops without any location.
 */
import { onBeforeUnmount, ref, shallowRef } from 'vue'
import { ApiError } from '@/services/http'
import {
  metresBetween,
  nearestOnRoute,
  routesApi,
  type LatLngPair,
  type RouteInstruction,
  type WalkingRoute,
} from '@/services/routesApi'

export const ARRIVAL_M = 25
export const OFF_ROUTE_M = 35
/** Fixes less precise than this never trigger a recalculation (the error would be the phone's, not the walk's). */
export const RELIABLE_ACCURACY_M = 50
const RECALC_INTERVAL_MS = 10_000

export type NavigationStatus =
  'idle' | 'locating' | 'routing' | 'navigating' | 'recalculating' | 'arrived' | 'error'
export type NavigationError = 'denied' | 'unsupported' | 'outsideCoverage' | 'notConnected' | 'routeError'

export interface Progress {
  offRoute: number
  remaining: number
  next: RouteInstruction | null
  distanceToNext: number
}

/** Where the visitor is along the route: distance off it, distance left, the next manoeuvre and how far it is. */
export function progressOn(route: WalkingRoute, position: LatLngPair): Progress {
  const g = route.geometry
  const cumulative = [0]
  for (let i = 1; i < g.length; i++) cumulative.push(cumulative[i - 1]! + metresBetween(g[i - 1]!, g[i]!))
  const total = cumulative[cumulative.length - 1] ?? 0
  const near = nearestOnRoute(g, position)
  const along = g.length > 1 ? near.along : 0
  const next =
    route.instructions.find(
      (step) => step.type !== 'depart' && (cumulative[step.index] ?? total) > along + 3,
    ) ?? null
  return {
    offRoute: g.length > 1 ? near.offRoute : metresBetween(g[0] ?? position, position),
    remaining: Math.max(0, total - along),
    next,
    distanceToNext: next ? Math.max(0, (cumulative[next.index] ?? total) - along) : 0,
  }
}

export function useWalkingNavigation() {
  const status = ref<NavigationStatus>('idle')
  const error = ref<NavigationError | null>(null)
  const position = shallowRef<LatLngPair | null>(null)
  const accuracy = ref<number | null>(null)
  const route = shallowRef<WalkingRoute | null>(null)
  const progress = shallowRef<Progress | null>(null)
  let target: LatLngPair | null = null
  let accessible = false
  let watchId: number | null = null
  let fetching = false
  let lastFetch = 0
  let offCount = 0

  async function fetchRoute(from: LatLngPair, recalculating: boolean) {
    if (!target || fetching) return
    fetching = true
    lastFetch = Date.now()
    status.value = recalculating ? 'recalculating' : 'routing'
    try {
      route.value = await routesApi.walking(from, target, accessible)
      offCount = 0
      error.value = null
      fetching = false
      if (watchId !== null) update()
    } catch (e) {
      const reason =
        e instanceof ApiError ? (e.details as { reason?: string } | undefined)?.reason : undefined
      route.value = null
      progress.value = null
      error.value =
        reason === 'outside_coverage'
          ? 'outsideCoverage'
          : reason === 'not_connected'
            ? 'notConnected'
            : 'routeError'
      status.value = 'error'
    } finally {
      fetching = false
    }
  }

  function update() {
    const here = position.value
    if (!here || !target) return
    if (metresBetween(here, target) <= ARRIVAL_M) {
      status.value = 'arrived'
      progress.value = route.value ? progressOn(route.value, here) : null
      return
    }
    if (!route.value) {
      if (status.value !== 'error' || Date.now() - lastFetch > RECALC_INTERVAL_MS)
        void fetchRoute(here, false)
      return
    }
    progress.value = progressOn(route.value, here)
    const reliable = (accuracy.value ?? Infinity) <= RELIABLE_ACCURACY_M
    offCount = progress.value.offRoute > OFF_ROUTE_M && reliable ? offCount + 1 : 0
    if (offCount >= 2 && Date.now() - lastFetch > RECALC_INTERVAL_MS) void fetchRoute(here, true)
    else if (!fetching) status.value = 'navigating'
  }

  function onFix(fix: GeolocationPosition) {
    position.value = [fix.coords.latitude, fix.coords.longitude]
    accuracy.value = Math.round(fix.coords.accuracy)
    if (status.value === 'arrived') return
    update()
  }

  function onError(e: GeolocationPositionError) {
    if (e.code === e.PERMISSION_DENIED) {
      error.value = 'denied'
      status.value = 'error'
      stop(false)
    }
    // Timeouts and temporary unavailability: keep watching, the next fix may arrive.
  }

  function start(to: LatLngPair, options: { accessible?: boolean } = {}) {
    target = to
    accessible = options.accessible ?? false
    route.value = null
    progress.value = null
    error.value = null
    if (typeof navigator === 'undefined' || !('geolocation' in navigator)) {
      error.value = 'unsupported'
      status.value = 'error'
      return
    }
    status.value = position.value ? 'routing' : 'locating'
    if (watchId === null)
      watchId = navigator.geolocation.watchPosition(onFix, onError, {
        enableHighAccuracy: true,
        maximumAge: 5000,
        timeout: 20000,
      })
    if (position.value) void fetchRoute(position.value, false)
  }

  function stop(reset = true) {
    if (watchId !== null) navigator.geolocation.clearWatch(watchId)
    watchId = null
    if (reset) {
      status.value = 'idle'
      route.value = null
      progress.value = null
      error.value = null
    }
  }

  onBeforeUnmount(() => stop(false))
  return { status, error, position, accuracy, route, progress, start, stop }
}
