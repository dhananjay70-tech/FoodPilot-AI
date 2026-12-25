import { useEffect, useRef, useState } from 'react'
import Icon from '../ui/Icon'
import { listOrders } from '../../services/orderService'
import { updateProfile } from '../../services/profileService'

const CITIES = ['Delhi', 'Bengaluru', 'Pune', 'Chennai', 'Mumbai', 'Hyderabad']

const STATUS_LABEL = {
  placed: 'Placed', confirmed: 'Confirmed', preparing: 'Preparing',
  out_for_delivery: 'Out for delivery', delivered: 'Delivered', cancelled: 'Cancelled',
}

const inr = (v) => `₹${Number(v ?? 0).toFixed(0)}`

// pf5 top header — location selector (real profile.city, writes back to the
// profile API), global search (routes into Explore), budget chip, real
// order notifications, and the live cart pill.
export default function AppHeader({ onMenu, user, onNavigate, onSearch, cartCount, cartTotal }) {
  const profile = user?.profile || {}
  const [city, setCity] = useState(profile.city || '')
  const [citySaved, setCitySaved] = useState(false)
  const [q, setQ] = useState('')
  const [notifOpen, setNotifOpen] = useState(false)
  const [orders, setOrders] = useState([])
  const notifRef = useRef(null)

  useEffect(() => { setCity(profile.city || '') }, [profile.city])

  useEffect(() => {
    let alive = true
    listOrders({ limit: 5 })
      .then((d) => { if (alive) setOrders(d.items || []) })
      .catch(() => {})
    return () => { alive = false }
  }, [notifOpen])

  useEffect(() => {
    function onDocClick(e) {
      if (notifRef.current && !notifRef.current.contains(e.target)) setNotifOpen(false)
    }
    document.addEventListener('click', onDocClick)
    return () => document.removeEventListener('click', onDocClick)
  }, [])

  async function changeCity(e) {
    const next = e.target.value
    setCity(next); setCitySaved(false)
    try {
      await updateProfile({ city: next || null })
      setCitySaved(true)
    } catch { /* keep local selection; profile page can retry */ }
  }

  function submitSearch(e) {
    e.preventDefault()
    const term = q.trim()
    if (term) onSearch(term)
  }

  const activeCount = orders.filter((o) => !['delivered', 'cancelled'].includes(o.status)).length

  return (
    <header className="app-header">
      <button className="hdr-icon-btn hdr-menu-btn" onClick={onMenu} aria-label="Open menu">
        <Icon name="menu" size={19} />
      </button>

      <label className="hdr-location">
        <Icon name="mapPin" size={15} />
        <select value={city} onChange={changeCity} aria-label="Delivery location">
          <option value="">Set location</option>
          {CITIES.map((c) => <option key={c} value={c}>{c}</option>)}
          {city && !CITIES.includes(city) && <option value={city}>{city}</option>}
        </select>
        {citySaved && <span className="hdr-saved">Saved</span>}
      </label>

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
