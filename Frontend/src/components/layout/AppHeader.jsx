import { useCallback, useEffect, useRef, useState } from 'react'
import Icon from '../ui/Icon'
import { listOrders } from '../../services/orderService'
import { listRestaurants } from '../../services/catalogService'
import { estimateRestaurantEta } from '../../services/locationService'
import { useLocation } from '../../context/LocationContext'
import LocationPicker from './LocationPicker'

const STATUS_LABEL = {
  placed: 'Placed', confirmed: 'Confirmed', preparing: 'Preparing',
  out_for_delivery: 'Out for delivery', delivered: 'Delivered', cancelled: 'Cancelled',
}

const inr = (v) => `₹${Number(v ?? 0).toFixed(0)}`

function haversineKm(aLat, aLon, bLat, bLon) {
  const R = 6371
  const rad = (d) => (d * Math.PI) / 180
  const dLat = rad(bLat - aLat)
  const dLon = rad(bLon - aLon)
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(rad(aLat)) * Math.cos(rad(bLat)) * Math.sin(dLon / 2) ** 2
  return 2 * R * Math.asin(Math.sqrt(h))
}

// pf5 top header — location picker (GPS/manual, real profile fields),
// global search (routes into Explore), budget chip, real order
// notifications, nearest-restaurant ETA, and the live cart pill.
export default function AppHeader({ onMenu, user, onNavigate, onSearch, cartCount, cartTotal }) {
  const profile = user?.profile || {}
  const { location, gps } = useLocation()
  const [pickerOpen, setPickerOpen] = useState(false)
  const closePicker = useCallback(() => setPickerOpen(false), [])
  const [q, setQ] = useState('')
  const [notifOpen, setNotifOpen] = useState(false)
  const [orders, setOrders] = useState([])
  const [eta, setEta] = useState(null) // { minutes, restaurant_name } | null
  const notifRef = useRef(null)
  const etaKeyRef = useRef('')

  useEffect(() => {
    let alive = true
    listOrders({ limit: 5 })
      .then((d) => { if (alive) setOrders(d.items || []) })
      .catch(() => {})
    return () => { alive = false }
  }, [notifOpen])

  // Distance-based ETA for the nearest restaurant, only when the saved
  // location has real coordinates.
  useEffect(() => {
    const { lat, lon } = location
    if (lat == null || lon == null) { etaKeyRef.current = ''; setEta(null); return }
    const key = `${lat},${lon},${location.city}`
    if (etaKeyRef.current === key) return
    etaKeyRef.current = key
    let alive = true
    ;(async () => {
      try {
        // Prefer restaurants in the user's city; fall back to the full
        // catalog (paginated, max 100 per request) when the city filter
        // has no results.
        let data = location.city
          ? await listRestaurants({ city: location.city, limit: 100 })
          : { items: [] }
        if (!(data.items || []).length) {
          data = await listRestaurants({ limit: 100 })
          if ((data.total || 0) > 100) {
            const more = await listRestaurants({ limit: 100, offset: 100 })
            data.items = [...(data.items || []), ...(more.items || [])]
          }
        }
        const items = (data.items || []).filter(
          (r) => r.lat != null && r.lng != null && r.is_open !== false,
        )
        if (!items.length) return
        let best = null
        let bestKm = Infinity
        for (const r of items) {
          const km = haversineKm(lat, lon, Number(r.lat), Number(r.lng))
          if (km < bestKm) { bestKm = km; best = r }
        }
        if (!best) return
        const est = await estimateRestaurantEta(best.id || best.restaurant_id || best.source_id, lat, lon)
        if (alive && est?.total_minutes != null) {
          setEta({ minutes: est.total_minutes, restaurant_name: best.name })
        }
      } catch {
        // ETA is best-effort; never block the header on it.
      }
    })()
    return () => { alive = false }
  }, [location])

  useEffect(() => {
    function onDocClick(e) {
      if (notifRef.current && !notifRef.current.contains(e.target)) setNotifOpen(false)
    }
    document.addEventListener('click', onDocClick)
    return () => document.removeEventListener('click', onDocClick)
  }, [])

  function submitSearch(e) {
    e.preventDefault()
    const term = q.trim()
    if (term) onSearch(term)
  }

  const activeCount = orders.filter((o) => !['delivered', 'cancelled'].includes(o.status)).length
  const locationLabel = gps.status === 'detecting' && !location.label
    ? 'Detecting…'
    : location.locality || location.city || profile.city || 'Set location'

  return (
    <header className="app-header">
      <button className="hdr-icon-btn hdr-menu-btn" onClick={onMenu} aria-label="Open menu">
        <Icon name="menu" size={19} />
      </button>

      <button className="hdr-location" onClick={() => setPickerOpen(true)} aria-label="Change delivery location">
        <Icon name="mapPin" size={15} />
        <span className="hdr-loc-text">
          <small>Deliver to</small>
          <strong>{locationLabel}</strong>
        </span>
        {eta && (
          <span className="hdr-eta" title={`Estimate for ${eta.restaurant_name}: preparation time plus straight-line travel`}>
            <Icon name="bike" size={12} /> est. {eta.minutes} min
          </span>
        )}
      </button>
      <LocationPicker open={pickerOpen} onClose={closePicker} />

      <form className="hdr-search" onSubmit={submitSearch} role="search">
        <Icon name="search" size={15} className="hdr-search-icon" />
        <input
          type="text"
          placeholder="Search dishes, cuisines or restaurants…"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          aria-label="Global search"
        />
        {q && (
          <button type="button" className="hdr-search-clear" onClick={() => setQ('')} aria-label="Clear search">
            <Icon name="x" size={13} />
          </button>
        )}
      </form>

      <div className="hdr-right">
        {profile.budget != null ? (
          <button className="hdr-budget" onClick={() => onNavigate('profile')} title="Your budget per order">
            <Icon name="trending" size={13} /> Budget {inr(profile.budget)}
          </button>
        ) : (
          <button className="hdr-budget hdr-budget-empty" onClick={() => onNavigate('profile')} title="Set a budget per order">
            Set budget
          </button>
        )}

        <div className="hdr-notif" ref={notifRef}>
          <button
            className="hdr-icon-btn"
            onClick={() => setNotifOpen((v) => !v)}
            aria-label="Notifications"
            aria-expanded={notifOpen}
          >
            <Icon name="bell" size={17} />
            {activeCount > 0 && <span className="hdr-notif-dot">{activeCount}</span>}
          </button>
          {notifOpen && (
            <div className="hdr-notif-drop">
              <p className="hdr-notif-title">Recent orders</p>
              {orders.length === 0 && <p className="hdr-notif-empty">No orders yet.</p>}
              {orders.map((o) => (
                <button key={o.id} className="hdr-notif-item" onClick={() => { setNotifOpen(false); onNavigate('orders') }}>
                  <span className="hdr-notif-status">{STATUS_LABEL[o.status] || o.status}</span>
                  <span className="hdr-notif-meta">
                    {o.items?.[0]?.restaurant_name || 'Order'} · {inr(o.total_amount)}
                  </span>
                </button>
              ))}
              <button className="hdr-notif-all" onClick={() => { setNotifOpen(false); onNavigate('orders') }}>
                View all orders
              </button>
            </div>
          )}
        </div>

        <button className="hdr-cart" onClick={() => onNavigate('cart')}>
          <Icon name="basket" size={16} />
          <span className="hdr-cart-count">{cartCount}</span>
          {cartTotal > 0 && <span className="hdr-cart-total">{inr(cartTotal)}</span>}
        </button>
      </div>
    </header>
  )
}
