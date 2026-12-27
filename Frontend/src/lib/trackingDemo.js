// SIMULATED DELIVERY: a preview of the tracking page. It runs only in this
// browser, on a copy of the order's pickups; nothing is sent to the server or
// saved, and every screen it produces is labelled as simulated.
import { metres, nearestIndex, pointAlong } from './tracking.js'

export const DEMO_SECONDS = 45
const AREA_METRES = 30000
const STEPS = [
  ['placed', 'Order placed', 0], ['confirmed', 'Kitchen confirmed', 0], ['preparing', 'Preparing', 7],
  ['picked_up', 'Rider picked up', 14], ['on_the_way', 'On the way', 18], ['delivered', 'Delivered', DEMO_SECONDS],
]

const at = (p) => [p.lat, p.lng]

// Which pickups to drive between, and where to. Uses the order's own delivery
// point when a restaurant can reach it, otherwise a made-up one close by.
export function demoScene(tracking) {
  const planned = (tracking.journeys || []).flatMap((j) => j.stops)
  const all = [...planned, ...(tracking.unreachable || [])].filter((s) => s.lat != null)
  if (!all.length) return null
  const real = tracking.destination && planned.length > 0
  const destination = real ? tracking.destination
    : { lat: all[0].lat + 0.009, lng: all[0].lng + 0.007 }
  const stops = (real ? planned : all.filter((s) => metres(at(s), at(destination)) <= AREA_METRES))
    .map((s, i, list) => ({ ...s, sequence: i + 1, of: list.length }))
  return { stops, destination, sampleDestination: !real }
}

// Road geometry for the preview, straight lines if routing cannot be reached.
export async function demoRoute(scene, fetcher = fetch) {
  const points = [...scene.stops.map(at), at(scene.destination)]
  try {
    const path = points.map(([lat, lng]) => `${lng},${lat}`).join(';')
    const res = await fetcher(`https://router.project-osrm.org/route/v1/driving/${path}?overview=full&geometries=geojson`)
    const best = (await res.json()).routes[0]
    return {
      geometry: best.geometry.coordinates.map(([lng, lat]) => [lat, lng]),
      road: true,
      minutes: Math.max(1, Math.round(best.duration / 60)),
      km: Math.round(best.distance / 10) / 100,
    }
  } catch {
    return { geometry: points, road: false, minutes: null, km: null }
  }
}

// The whole page's state `seconds` into the preview.
export function demoFrame(tracking, scene, route, seconds) {
  const t = Math.min(Math.max(seconds, 0), DEMO_SECONDS)
  const start = STEPS.find(([key]) => key === 'picked_up')[2]
  const progress = Math.max(0, (t - start) / (DEMO_SECONDS - start))
  const position = pointAlong(route.geometry, progress)
  const passed = nearestIndex(route.geometry, position).index
  const delivered = t >= DEMO_SECONDS

  // the first pickup is at the start; later ones once the rider reaches them
  const stops = scene.stops.map((s, i) => ({
    ...s,
    picked_up: t >= start && (i === 0 || passed >= nearestIndex(route.geometry, at(s)).index),
  }))
  const current = delivered ? STEPS.length : STEPS.findLastIndex(([, , from]) => t >= from)
  const steps = STEPS.map(([key, label], i) => ({
    key, label, at: null, state: i < current ? 'done' : i === current ? 'current' : 'todo',
  }))
  const minutes = route.minutes == null ? null : Math.ceil(route.minutes * (1 - progress))

  return {
    ...tracking,
    demo: true,
    status: delivered ? 'delivered' : t >= start ? 'out_for_delivery' : 'preparing',
    destination: scene.destination,
    can_set_destination: false,
    steps,
    unreachable: [],
    eta: { at: null, message: `Fast demo · ${Math.ceil(DEMO_SECONDS - t)}s until delivery` },
    demoMinutes: delivered ? 0 : minutes,
    journeys: [{
      key: 'demo',
      rider: {
        name: 'Demo rider', vehicle_type: 'Scooter', phone: null, delivered_at: null,
        location: { lat: position[0], lng: position[1], stale: false, updated_at: null },
      },
      rider_message: 'Simulated rider. No real person or GPS.',
      stops,
      route: {
        available: true, from_rider: true, geometry: route.geometry, direct_km: null, reason: null,
        distance_km: route.km == null ? '—' : Math.round(route.km * (1 - progress) * 100) / 100,
        duration_minutes: minutes ?? '—',
      },
    }],
  }
}
