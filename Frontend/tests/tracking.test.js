import test from 'node:test'
import assert from 'node:assert/strict'
import {
  currentStep, initials, mapBounds, mapLine, minutesAway, nextPickup, pathBetween, pointAlong,
} from '../src/lib/tracking.js'
import { DEMO_SECONDS, demoFrame, demoRoute, demoScene } from '../src/lib/trackingDemo.js'

const home = { lat: 12.95, lng: 77.6 }
const stop = (id, lat, extra = {}) => ({ id, name: id, city: 'Bengaluru', lat, lng: 77.6, items: [], picked_up: false, ...extra })
const journey = {
  stops: [stop('a', 12.97), stop('b', 12.96)],
  rider: null,
  route: { available: true, from_rider: false, geometry: [[12.97, 77.6], [12.96, 77.6], [12.95, 77.6]], direct_km: null },
}

test('frames only this journey, and nothing when there is no location', () => {
  assert.equal(mapBounds(home, journey).length, 6)
  assert.deepEqual(mapBounds(home, { stops: [], rider: null, route: { geometry: [] } }), [[12.95, 77.6]])
  assert.deepEqual(mapBounds(null, null), [])
})

test('draws the road route, or a straight line that says so', () => {
  assert.equal(mapLine(home, journey).road, true)
  const down = { ...journey, route: { available: false, from_rider: false, geometry: [], direct_km: 2.4 } }
  assert.equal(mapLine(home, down).road, false)
  assert.equal(mapLine(home, down).points.length, 3)
  assert.equal(mapLine(home, { ...down, route: { ...down.route, direct_km: null } }), null)
})

test('next pickup, step, initials and minutes', () => {
  assert.equal(nextPickup({ stops: [stop('a', 1, { picked_up: true }), stop('b', 2)] }).id, 'b')
  assert.equal(currentStep([{ state: 'done' }, { state: 'current', label: 'x' }]).label, 'x')
  assert.equal(initials('ravi kumar singh'), 'RK')
  assert.equal(initials(null), '')
  assert.equal(minutesAway(null), null)
  assert.equal(minutesAway(new Date(600000).toISOString(), 0), 10)
  assert.equal(minutesAway(new Date(0).toISOString(), 60000), 0)
})

test('rider glides along the road between two fixes on it, else straight', () => {
  const road = [[0, 0], [0, 0.001], [0.001, 0.001]]
  assert.deepEqual(pathBetween(road, [0, 0], [0.001, 0.001]), [[0, 0], [0, 0.001], [0.001, 0.001], [0.001, 0.001]])
  assert.deepEqual(pathBetween(road, [1, 1], [2, 2]), [[1, 1], [2, 2]])
  assert.deepEqual(pointAlong([[0, 0], [0, 0.002]], 0.5), [0, 0.001])
  assert.deepEqual(pointAlong([[0, 0], [0, 0.002]], 2), [0, 0.002])
})

const real = {
  destination: home,
  journeys: [{ key: 'unassigned', stops: journey.stops }],
  unreachable: [],
}

test('demo runs on a copy and is marked as simulated', async () => {
  const before = JSON.stringify(real)
  const scene = demoScene(real)
  const route = await demoRoute(scene, async () => { throw new Error('offline') })
  assert.equal(route.road, false)
  const start = demoFrame(real, scene, route, 0)
  const end = demoFrame(real, scene, route, DEMO_SECONDS)
  assert.ok(start.demo && start.journeys[0].rider.name === 'Demo rider')
  assert.equal(start.journeys[0].rider.phone, null)
  assert.equal(end.status, 'delivered')
  assert.ok(end.journeys[0].stops.every((s) => s.picked_up))
  assert.equal(JSON.stringify(real), before)
})

test('demo uses a sample drop point when the order cannot reach its own', () => {
  const scene = demoScene({ destination: { lat: 27, lng: 75 }, journeys: [{ stops: [] }], unreachable: [stop('a', 12.97), stop('far', 18.5)] })
  assert.ok(scene.sampleDestination)
  assert.deepEqual(scene.stops.map((s) => s.id), ['a'])
})
