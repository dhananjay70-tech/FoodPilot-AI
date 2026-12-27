import { lazy, Suspense, useCallback, useEffect, useState } from 'react'
import Icon from '../components/ui/Icon'
import { inr } from '../lib/format'
import { listOrders } from '../services/orderService'
import { isActiveOrder } from '../lib/orders'
import '../agent.css'
import '../tracking.css'

// Leaflet is only downloaded when someone opens this page
const LiveTracking = lazy(() => import('../components/orders/LiveTracking'))

const POLL_MS = 30000

// Orders still on their way; the open one shows its map and journey.
export default function TrackingView({ onNavigate }) {
  const [orders, setOrders] = useState(null)
  // undefined until the first list arrives, null once the viewer closes it
  const [open, setOpen] = useState(undefined)
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    try {
      const data = await listOrders({ limit: 50 })
      const active = (data.items || []).filter(isActiveOrder)
      setOrders(active)
      // stays on the chosen order, so its delivered or cancelled end is seen
      setOpen((chosen) => (chosen === undefined ? active[0] : chosen))
      setError('')
    } catch (e) {
      setError(e.message)
    }
  }, [])

  useEffect(() => {
    load()
    const timer = setInterval(() => { if (!document.hidden) load() }, POLL_MS)
    return () => clearInterval(timer)
  }, [load])

  const rows = orders && open && !orders.some((o) => o.id === open.id) ? [open, ...orders] : orders

  return (
    <div className="trk-page">
      <header className="trk-title">
        <h1>Your orders</h1>
        <button type="button" onClick={() => onNavigate('dashboard')} aria-label="Close tracking">
          <Icon name="x" size={22} />
        </button>
      </header>

      {error && <div className="panel-error" role="alert">{error} <button className="link-btn" onClick={load}>Try again</button></div>}
      {orders === null && !error && <div className="muted">Loading your orders…</div>}
      {rows?.length === 0 && (
        <div className="cart-empty">
          <p className="muted">No orders on the way.</p>
          <button className="btn-ghost" onClick={() => onNavigate('orders')}>See order history</button>
        </div>
      )}

      {rows?.map((o) => (
        <div key={o.id} className="trk-order">
          <button type="button" className="trk-order-head" aria-expanded={open?.id === o.id} onClick={() => setOpen(open?.id === o.id ? null : o)}>
            <span aria-hidden="true">{open?.id === o.id ? '▼' : '▶'}</span>
            {new Date(o.created_at).toLocaleString()} · {inr(o.total_amount)}
          </button>
          {open?.id === o.id && (
            <Suspense fallback={<div className="muted">Loading your delivery…</div>}>
              <LiveTracking key={o.id} orderId={o.id} />
            </Suspense>
          )}
        </div>
      ))}
    </div>
  )
}
