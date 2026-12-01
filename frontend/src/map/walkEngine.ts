/**
 * Street-level virtual walking, constrained to geometry that is actually mapped:
 *
 * - Free walking moves only along the mapped pedestrian network (OpenStreetMap walkable ways, Phase D). The visitor
 *   chooses a street at each junction by turning towards it. There is no verified walkable-surface data (squares,
 *   courtyards, pavements as areas), so walking off the network is not offered: it could pass through buildings,
 *   the river or private ground.
 * - Guided walking follows a reviewed route polyline (a tour's routed legs).
 *
 * Positions are geographic (latitude, longitude). There is no elevation model, so the ground is flat.
 */
import { metresBetween, type LatLngPair } from '@/services/routesApi'

export const EYE_HEIGHT_M = 1.7
/** Largest angle between the visitor's direction and a street for that street to be taken at a junction. */
export const JUNCTION_TOLERANCE_DEG = 70
export const SPEEDS = { slow: 0.8, normal: 1.4, fast: 3 } as const
export type Speed = keyof typeof SPEEDS

export interface NetworkWay {
  name: string | null
  highway: string
  steps: boolean
}
export interface NetworkData {
  attribution: string
  bbox: number[] | null
  nodes: LatLngPair[]
  edges: [number, number, number][]
  ways: NetworkWay[]
}

export function bearing(a: LatLngPair, b: LatLngPair): number {
  const lat1 = (a[0] * Math.PI) / 180
  const lat2 = (b[0] * Math.PI) / 180
  const dLng = ((b[1] - a[1]) * Math.PI) / 180
  const x = Math.sin(dLng) * Math.cos(lat2)
  const y = Math.cos(lat1) * Math.sin(lat2) - Math.sin(lat1) * Math.cos(lat2) * Math.cos(dLng)
  return ((Math.atan2(x, y) * 180) / Math.PI + 360) % 360
}
/** Smallest signed difference b - a in degrees (-180..180). */
export function angleDiff(a: number, b: number): number {
  return ((b - a + 540) % 360) - 180
}
export function lerp(a: LatLngPair, b: LatLngPair, t: number): LatLngPair {
  return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]
}

interface Link {
  to: number
  way: number
  length: number
}

/** A position on the network: on the edge a→b, `along` metres from a. */
export interface NetworkPosition {
  a: number
  b: number
  along: number
}

export interface StepResult {
  position: NetworkPosition
  /** Direction of travel at the new position. */
  travelBearing: number
  /** Stopped at a junction or dead end: no mapped way within the tolerance of the requested direction. */
  blocked: boolean
}

export class WalkNetwork {
  readonly nodes: LatLngPair[]
  readonly ways: NetworkWay[]
  readonly links: Link[][]

  constructor(data: NetworkData) {
    this.nodes = data.nodes
    this.ways = data.ways
    this.links = data.nodes.map(() => [])
    for (const [a, b, way] of data.edges) {
      const length = metresBetween(data.nodes[a]!, data.nodes[b]!)
      this.links[a]!.push({ to: b, way, length })
      this.links[b]!.push({ to: a, way, length })
    }
  }

  nearestNode(p: LatLngPair): { node: number; distance: number } {
    let node = -1
    let distance = Infinity
    this.nodes.forEach((n, i) => {
      if (!this.links[i]!.length) return
      const d = metresBetween(p, n)
      if (d < distance) [node, distance] = [i, d]
    })
    return { node, distance }
  }

  length(pos: NetworkPosition): number {
    return this.links[pos.a]!.find((l) => l.to === pos.b)?.length ?? 0
  }
  way(pos: NetworkPosition): NetworkWay | undefined {
    const link = this.links[pos.a]!.find((l) => l.to === pos.b)
    return link ? this.ways[link.way] : undefined
  }
  point(pos: NetworkPosition): LatLngPair {
    const length = this.length(pos)
    return lerp(this.nodes[pos.a]!, this.nodes[pos.b]!, length ? pos.along / length : 0)
  }
  edgeBearing(pos: NetworkPosition): number {
    return bearing(this.nodes[pos.a]!, this.nodes[pos.b]!)
  }

  /** Best street leaving `node` towards `direction` (never the one we came along, unless it is the only one). */
  private choose(node: number, direction: number, cameFrom: number | null): Link | null {
    let best: Link | null = null
    let bestDiff = Infinity
    for (const link of this.links[node]!) {
      if (link.to === cameFrom) continue
      const diff = Math.abs(angleDiff(direction, bearing(this.nodes[node]!, this.nodes[link.to]!)))
      if (diff < bestDiff) [best, bestDiff] = [link, diff]
    }
    return best && bestDiff <= JUNCTION_TOLERANCE_DEG ? best : null
  }

  /** Start on the street nearest `p` that runs closest to `direction`. */
  start(p: LatLngPair, direction: number): NetworkPosition {
    const { node } = this.nearestNode(p)
    let best = this.links[node]![0]!
    let bestDiff = Infinity
    for (const link of this.links[node]!) {
      const diff = Math.abs(angleDiff(direction, bearing(this.nodes[node]!, this.nodes[link.to]!)))
      if (diff < bestDiff) [best, bestDiff] = [link, diff]
    }
    return { a: node, b: best.to, along: 0 }
  }

  /**
   * Move `metres` (≥ 0) along the network in the direction closest to `direction`: along the current street, and at
   * each junction onto the street closest to that direction. Stops at a junction when no street is close enough.
   */
  advance(start: NetworkPosition, metres: number, direction: number): StepResult {
    let pos = { ...start }
    let length = this.length(pos)
    // Walk towards whichever end of the current edge lies in the requested direction.
    if (Math.abs(angleDiff(direction, this.edgeBearing(pos))) > 90)
      pos = { a: pos.b, b: pos.a, along: length - pos.along }
    let remaining = metres
    for (let guard = 0; guard < 500; guard++) {
      const room = length - pos.along
      if (remaining <= room) {
        pos.along += remaining
        return { position: pos, travelBearing: this.edgeBearing(pos), blocked: false }
      }
      remaining -= room
      const next = this.choose(pos.b, direction, pos.a)
      if (!next) {
        pos.along = length
        return { position: pos, travelBearing: this.edgeBearing(pos), blocked: true }
      }
      pos = { a: pos.b, b: next.to, along: 0 }
      length = next.length
    }
    return { position: pos, travelBearing: this.edgeBearing(pos), blocked: false }
  }

  /** Streets leaving the node the visitor stands at (or is within `radius` metres of), as bearings. */
  junctionBearings(pos: NetworkPosition, radius = 4): number[] {
    const length = this.length(pos)
    const node = pos.along <= radius ? pos.a : length - pos.along <= radius ? pos.b : null
    if (node === null) return []
    return this.links[node]!.map((l) => bearing(this.nodes[node]!, this.nodes[l.to]!))
  }
}

/** A reviewed route polyline walked by distance from its start. */
export class GuidedPath {
  readonly points: LatLngPair[]
  readonly cumulative: number[]
  readonly length: number

  constructor(points: LatLngPair[]) {
    this.points = points.filter((p, i) => i === 0 || metresBetween(points[i - 1]!, p) > 0.01)
    this.cumulative = [0]
    for (let i = 1; i < this.points.length; i++)
      this.cumulative.push(this.cumulative[i - 1]! + metresBetween(this.points[i - 1]!, this.points[i]!))
    this.length = this.cumulative[this.cumulative.length - 1] ?? 0
  }

  private segment(s: number): number {
    let lo = 0
    let hi = this.cumulative.length - 1
    while (hi - lo > 1) {
      const mid = (lo + hi) >> 1
      if (this.cumulative[mid]! <= s) lo = mid
      else hi = mid
    }
    return lo
  }

  at(distance: number): LatLngPair {
    const s = Math.max(0, Math.min(this.length, distance))
    const i = this.segment(s)
    const a = this.points[i]!
    const b = this.points[i + 1] ?? a
    const span = (this.cumulative[i + 1] ?? s) - this.cumulative[i]!
    return lerp(a, b, span > 0 ? (s - this.cumulative[i]!) / span : 0)
  }

  /** Direction of travel, looking a few metres ahead so corners are turned smoothly rather than snapped. */
  bearingAt(distance: number, lookahead = 6): number {
    const here = this.at(distance)
    const ahead = this.at(Math.min(this.length, distance + lookahead))
    if (metresBetween(here, ahead) > 0.5) return bearing(here, ahead)
    return bearing(this.at(Math.max(0, distance - lookahead)), here)
  }
}

/** Turn `current` towards `target` by at most `maxStep` degrees. */
export function approachBearing(current: number, target: number, maxStep: number): number {
  const diff = angleDiff(current, target)
  const step = Math.max(-maxStep, Math.min(maxStep, diff))
  return (current + step + 360) % 360
}
