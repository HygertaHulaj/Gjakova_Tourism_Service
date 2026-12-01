/** Virtual walking stays on mapped geometry: network walking, junction choice, guided route distance. */
import { describe, expect, it } from 'vitest'
import { metresBetween, type LatLngPair } from '@/services/routesApi'
import { angleDiff, approachBearing, bearing, GuidedPath, WalkNetwork, type NetworkData } from './walkEngine'

// A plus-shaped junction (node 0 in the centre) with ~100 m arms north, east and south, and a dead-end west arm
// that is steps. Node 5 is isolated (not on the network).
const C: LatLngPair = [42.38, 20.43]
const dLat = 100 / 111_320
const dLng = 100 / (111_320 * Math.cos((42.38 * Math.PI) / 180))
const data: NetworkData = {
  attribution: '© OpenStreetMap contributors',
  bbox: null,
  nodes: [
    C,
    [C[0] + dLat, C[1]],
    [C[0], C[1] + dLng],
    [C[0] - dLat, C[1]],
    [C[0], C[1] - dLng],
    [42.5, 20.5],
  ],
  edges: [
    [0, 1, 0],
    [0, 2, 1],
    [0, 3, 0],
    [0, 4, 2],
  ],
  ways: [
    { name: 'Rruga Nord-Jug', highway: 'pedestrian', steps: false },
    { name: 'Rruga Lindje', highway: 'footway', steps: false },
    { name: null, highway: 'steps', steps: true },
  ],
}

describe('network walking', () => {
  const net = new WalkNetwork(data)

  it('starts on the street closest to the requested direction and never on an isolated node', () => {
    const pos = net.start([C[0] + 0.00001, C[1]], 85)
    expect(pos.a).toBe(0)
    expect(pos.b).toBe(2) // east
    expect(net.nearestNode([42.5, 20.5]).node).not.toBe(5)
  })

  it('moves along the street by real distance', () => {
    const start = net.start(C, 0)
    const step = net.advance(start, 30, 0)
    expect(step.blocked).toBe(false)
    expect(metresBetween(C, net.point(step.position))).toBeCloseTo(30, 0)
    expect(Math.abs(angleDiff(0, step.travelBearing))).toBeLessThan(1)
  })

  it('takes the street the visitor turns towards at a junction', () => {
    // Walk south from the north arm, through the junction, heading east: ends on the east arm.
    const north = { a: 1, b: 0, along: 0 }
    const right = net.advance(north, 130, 90)
    expect(right.position.a).toBe(0)
    expect(right.position.b).toBe(2)
    expect(metresBetween(C, net.point(right.position))).toBeCloseTo(30, 0)
    // Heading straight on (south) continues south instead.
    const straight = net.advance(north, 130, 180)
    expect(straight.position.b).toBe(3)
  })

  it('stops at a junction when no mapped street lies in the requested direction', () => {
    const east = { a: 0, b: 2, along: 0 }
    // At the end of the east arm (a dead end) there is nothing further east.
    const end = net.advance(east, 150, 90)
    expect(end.blocked).toBe(true)
    expect(metresBetween(net.point(end.position), data.nodes[2]!)).toBeLessThan(0.5)
  })

  it('walking backwards turns round along the same street', () => {
    const pos = net.advance(net.start(C, 0), 50, 0).position
    const back = net.advance(pos, 20, 180)
    expect(metresBetween(C, net.point(back.position))).toBeCloseTo(30, 0)
  })

  it('reports the street and the junction directions', () => {
    expect(net.way({ a: 0, b: 2, along: 10 })?.name).toBe('Rruga Lindje')
    expect(net.way({ a: 0, b: 4, along: 10 })?.steps).toBe(true)
    expect(
      net
        .junctionBearings({ a: 0, b: 1, along: 1 })
        .map(Math.round)
        .sort((x, y) => x - y),
    ).toEqual([0, 90, 180, 270])
    expect(net.junctionBearings({ a: 0, b: 1, along: 50 })).toEqual([])
  })
})

describe('guided path', () => {
  const path = new GuidedPath([C, data.nodes[2]!, [C[0] - dLat, C[1] + dLng]])

  it('walks by distance along the polyline and clamps at both ends', () => {
    expect(path.length).toBeCloseTo(200, 0)
    expect(metresBetween(path.at(150), [C[0] - dLat / 2, C[1] + dLng])).toBeLessThan(0.5)
    expect(path.at(-10)).toEqual(C)
    expect(metresBetween(path.at(999), [C[0] - dLat, C[1] + dLng])).toBeLessThan(0.01)
  })

  it('looks ahead around corners', () => {
    expect(Math.round(path.bearingAt(10))).toBe(90)
    expect(Math.round(path.bearingAt(120))).toBe(180)
    const corner = path.bearingAt(97)
    expect(corner).toBeGreaterThan(90)
    expect(corner).toBeLessThan(180)
  })
})

describe('bearings', () => {
  it('measures and eases directions without wrapping errors', () => {
    expect(Math.round(bearing(C, data.nodes[1]!))).toBe(0)
    expect(angleDiff(350, 10)).toBe(20)
    expect(approachBearing(350, 10, 5)).toBe(355)
    expect(approachBearing(350, 10, 90)).toBe(10)
  })
})
