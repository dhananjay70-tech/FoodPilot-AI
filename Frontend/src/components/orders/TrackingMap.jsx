import { useEffect, useRef, useState } from 'react'
import L from 'leaflet'
import { MapContainer, Marker, Polyline, TileLayer, Tooltip, useMap, useMapEvents } from 'react-leaflet'
import 'leaflet/dist/leaflet.css'
import { mapBounds, mapLine, nextPickup, pathBetween, pointAlong } from '../../lib/tracking'

const svg = (body, size = 18) => `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${body}</svg>`
const STORE = svg('<path d="M4 10v10h16V10M3 9l2-5h14l2 5M3 9a3 3 0 0 0 6 0 3 3 0 0 0 6 0 3 3 0 0 0 6 0M10 20v-5h4v5"/>')
const HOME = svg('<path d="M4 11l8-7 8 7M6 10v10h12V10M10 20v-6h4v6"/>')
const SCOOTER = `<svg viewBox="0 0 48 48" width="40" height="40" aria-hidden="true">
  <circle cx="13" cy="37" r="5" fill="#2b1a14"/><circle cx="37" cy="37" r="5" fill="#2b1a14"/>
  <path d="M8 34c1-7 7-9 13-7l5 6h6l2-13h-4v-3h7l-2 16c5 0 8 3 8 6H28c-2 0-3-1-4-2l-4-5c-3-1-6 0-6 4z" fill="#d9541e"/>
  <rect x="6" y="18" width="11" height="10" rx="2" fill="#f0a52e"/>
  <path d="M19 16c3-2 7-1 8 2l2 6 5 1-1 3-7-1-2-4-3 5 6 4-3 2-8-6z" fill="#a83a1c"/>
  <circle cx="24" cy="10" r="5" fill="#d9541e"/><path d="M25 9h5v3h-5z" fill="#2b1a14"/></svg>`

const teardrop = (kind, glyph) => L.divIcon({
  className: `trk-pin trk-pin-${kind}`, html: `<span><i>${glyph}</i></span>`, iconSize: [40, 48], iconAnchor: [20, 46],
})
const numbered = (n) => L.divIcon({ className: 'trk-stop', html: `<span>${n}</span>`, iconSize: [30, 30], iconAnchor: [15, 15] })
const scooter = (stale) => L.divIcon({
  className: `trk-rider ${stale ? 'stale' : ''}`, html: `<span>${SCOOTER}</span>`, iconSize: [56, 56], iconAnchor: [28, 28],
})

const still = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches

// Glides from the previous fix to the newest one, along the road where it can.
function Rider({ position, geometry, stale, duration, follow }) {
  const map = useMap()
  const marker = useRef(null)
  const [first] = useState(position)
  const shown = useRef(position)
  const road = useRef(geometry)
  const following = useRef(follow)
  following.current = follow
  const [lat, lng] = position

  // declared before the effect below, so it still sees the road being left
  useEffect(() => {
    const path = pathBetween(road.current, shown.current, [lat, lng])
    const began = performance.now()
    const length = still() ? 0 : duration
    let frame
    const step = (now) => {
      const t = length ? Math.min(1, (now - began) / length) : 1
      shown.current = pointAlong(path, t)
      marker.current?.setLatLng(shown.current)
      if (following.current) map.setView(shown.current, map.getZoom(), { animate: false })
      if (t < 1) frame = requestAnimationFrame(step)
    }
    frame = requestAnimationFrame(step)
    return () => cancelAnimationFrame(frame)
  }, [lat, lng, duration, map])

  useEffect(() => { road.current = geometry }, [geometry])

  useEffect(() => {
    if (follow) map.setView(shown.current, Math.max(map.getZoom(), 16))
  }, [follow, map])

  return (
    <Marker ref={marker} position={first} icon={scooter(stale)} zIndexOffset={1000} alt="Delivery partner">
      <Tooltip direction="top" offset={[0, -24]}>{stale ? 'Last known position' : 'Delivery partner'}</Tooltip>
    </Marker>
  )
}

// Re-frames when the journey or its set of markers changes, not on every rider
// move, so polling never undoes the viewer's own zoom.
function FitView({ shape, points }) {
  const map = useMap()
  const latest = useRef(points)
  latest.current = points
  useEffect(() => {
    if (latest.current.length) map.fitBounds(latest.current, { padding: [46, 46], maxZoom: 15 })
  }, [shape, map])
  useEffect(() => {
    const watch = new ResizeObserver(() => map.invalidateSize())
    watch.observe(map.getContainer())
    return () => watch.disconnect()
  }, [map])
  return null
}

function Events({ picking, onPick, onDrag }) {
  useMapEvents({
    dragstart: onDrag,
    click: ({ latlng }) => {
      if (picking) onPick({ lat: Number(latlng.lat.toFixed(6)), lng: Number(latlng.wrap().lng.toFixed(6)) })
    },
  })
  return null
}

// One journey on OpenStreetMap. `picking` turns a click into `onPick`.
export default function TrackingMap({ destination, journey, demo, picking, picked, onPick }) {
  const [follow, setFollow] = useState(false)
  const [tilesFailed, setTilesFailed] = useState(false)
  const points = mapBounds(destination, journey)
  const location = journey?.rider?.location

  if (!points.length) return <p className="trk-nomap">No location is recorded for this order yet.</p>

  const line = mapLine(destination, journey)
  const next = nextPickup(journey)
  const shape = `${journey.key}|${journey.stops.map((s) => s.id).join()}|${destination?.lat},${destination?.lng}|${Boolean(location)}|${Boolean(line)}`

  return (
    <div className={`trk-map ${picking ? 'picking' : ''}`}>
      <MapContainer center={points[0]} zoom={14} scrollWheelZoom={false} className="trk-leaflet">
        <TileLayer
          url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
          maxZoom={19}
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          eventHandlers={{ tileerror: () => setTilesFailed(true), tileload: () => setTilesFailed(false) }}
        />
        {line && <Polyline positions={line.points} pathOptions={{ className: 'trk-casing', color: '#fff', weight: 11, opacity: 0.9 }} />}
        {line && (
          <Polyline
            positions={line.points}
            pathOptions={{ className: line.road ? 'trk-route-line' : 'trk-direct-line', color: line.road ? '#d9541e' : '#8a7d74', weight: 6 }}
          />
        )}
        {journey.stops.filter((s) => s.lat != null).map((s) => (
          <Marker
            key={s.id}
            position={[s.lat, s.lng]}
            icon={s.id === next?.id || journey.stops.length === 1 ? teardrop('restaurant', STORE) : numbered(s.sequence)}
            alt={s.name}
          >
            <Tooltip direction="top" offset={[0, -30]}>{journey.stops.length > 1 ? `Pickup ${s.sequence}: ` : ''}{s.name}</Tooltip>
          </Marker>
        ))}
        {destination && (
          <Marker position={[destination.lat, destination.lng]} icon={teardrop('home', HOME)} alt="Delivery point">
            <Tooltip direction="top" offset={[0, -40]}>Delivery point</Tooltip>
          </Marker>
        )}
        {picked && <Marker position={[picked.lat, picked.lng]} icon={teardrop('home new', HOME)} alt="New delivery point" />}
        {location && (
          <Rider
            position={[location.lat, location.lng]}
            geometry={journey.route.geometry}
            stale={location.stale}
            duration={demo ? 900 : 9000}
            follow={follow}
          />
        )}
        <FitView shape={shape} points={points} />
        <Events picking={picking} onPick={onPick} onDrag={() => setFollow(false)} />
      </MapContainer>

      {demo && <span className="trk-demo-chip">Demo route</span>}
      <button
        type="button"
        className="trk-follow"
        aria-pressed={follow}
        disabled={!location}
        title={location ? 'Keep the map on the delivery partner' : 'Available once the delivery partner shares a location'}
        onClick={() => setFollow((v) => !v)}
      >
        <span aria-hidden="true">◎</span> {follow ? 'Following' : 'Follow rider'}
      </button>
      {tilesFailed && <p className="trk-tiles" role="status">Map images could not be loaded. Check your connection.</p>}
    </div>
  )
}
