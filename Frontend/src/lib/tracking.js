// Pure helpers for the tracking page. Only positions and times the server sent
// are used; anything missing is simply left out.

export const TRACK_POLL_MS = 10000

const has = (p) => Number.isFinite(p?.lat) && Number.isFinite(p?.lng)

export const initials = (name) => (name || '').trim().split(/\s+/).slice(0, 2)
  .map((part) => part[0]?.toUpperCase() || '').join('')

// whole minutes until `at`, never negative; null without a time
export function minutesAway(at, now = Date.now()) {
  if (!at) return null
  return Math.max(0, Math.round((new Date(at).getTime() - now) / 60000))
}

// the stop the rider still has to visit first
export const nextPickup = (journey) => journey?.stops.find((s) => !s.picked_up) || null

export const currentStep = (steps) => steps?.find((s) => s.state === 'current')
  || [...(steps || [])].reverse().find((s) => s.state === 'done') || null

// What the map frames. Stops outside the delivery area are not part of a
// journey, so the view never zooms out to reach them.
export function mapBounds(destination, journey) {
  const points = (journey?.stops || []).filter(has).map((s) => [s.lat, s.lng])
  if (has(destination)) points.push([destination.lat, destination.lng])
  const location = journey?.rider?.location
  if (has(location)) points.push([location.lat, location.lng])
  return [...points, ...(journey?.route?.geometry || [])]
}

// The road route when there is one; otherwise a straight line marked as such.
export function mapLine(destination, journey) {
  const route = journey?.route
  if (!route) return null
  if (route.available && route.geometry.length > 1) return { points: route.geometry, road: true }
  if (route.direct_km == null || !has(destination)) return null
  const location = journey.rider?.location
  const start = route.from_rider && has(location) ? [[location.lat, location.lng]] : []
  const stops = journey.stops.filter((s) => has(s) && !(route.from_rider && s.picked_up))
  const points = [...start, ...stops.map((s) => [s.lat, s.lng]), [destination.lat, destination.lng]]
  return points.length > 1 ? { points, road: false } : null
}

export function routeSummary(route) {
  if (!route) return ''
  if (route.available) return `${route.distance_km} km to go by road · about ${route.duration_minutes} min drive`
  if (route.direct_km != null) return `${route.direct_km} km in a straight line. ${route.reason}`
  return route.reason || ''
}

// flat-earth metres: plenty for comparing points a few kilometres apart
export function metres([aLat, aLng], [bLat, bLng]) {
  const x = (bLng - aLng) * Math.cos(((aLat + bLat) / 2) * Math.PI / 180)
  return Math.hypot(x, bLat - aLat) * 111320
}

export function nearestIndex(path, point) {
  let best = -1
  let away = Infinity
  path.forEach((p, i) => {
    const d = metres(p, point)
    if (d < away) { away = d; best = i }
  })
  return { index: best, away }
}

// The way from one real fix to the next: along the road it was following when
// both fixes are on it, otherwise a straight step. Never past the newest fix.
export function pathBetween(geometry, from, to) {
  if (geometry?.length > 1) {
    const a = nearestIndex(geometry, from)
    const b = nearestIndex(geometry, to)
    if (a.away < 80 && b.away < 80 && b.index > a.index) {
      return [from, ...geometry.slice(a.index + 1, b.index + 1), to]
    }
  }
  return [from, to]
}

// the point a fraction `t` (0..1) of the way along a path, by distance
export function pointAlong(path, t) {
  if (t <= 0 || path.length < 2) return path[0]
  const lengths = path.slice(1).map((p, i) => metres(path[i], p))
  let left = Math.min(t, 1) * lengths.reduce((sum, d) => sum + d, 0)
  for (let i = 0; i < lengths.length; i += 1) {
    if (left <= lengths[i]) {
      const f = lengths[i] ? left / lengths[i] : 0
      return [path[i][0] + (path[i + 1][0] - path[i][0]) * f, path[i][1] + (path[i + 1][1] - path[i][1]) * f]
    }
    left -= lengths[i]
  }
  return path.at(-1)
}
