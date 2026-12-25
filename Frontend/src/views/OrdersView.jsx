import { useCallback, useEffect, useState } from 'react'
import { listOrders } from '../services/orderService'

const inr = (v) => `₹${Number(v ?? 0).toFixed(2).replace(/\.00$/, '')}`

const STATUS_LABEL = {
  placed: 'Placed', confirmed: 'Confirmed', preparing: 'Preparing',
  out_for_delivery: 'Out for delivery', delivered: 'Delivered', cancelled: 'Cancelled',
}

// My Orders — real order history from GET /api/v1/orders. Read-only; order
// placement goes through the agent's confirmation flow.
export default function OrdersView() {
  const [orders, setOrders] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [openId, setOpenId] = useState(null)

  const load = useCallback(async () => {
    setLoading(true); setError('')
    try {
      const data = await listOrders({ limit: 50 })
      setOrders(data.items || [])
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { load() }, [load])

  return (
    <div className="orders-view">
      <header className="view-header">
        <h1>My orders</h1>
        <p className="muted">Your order history. To place a new order, ask the assistant.</p>
      </header>

      {error && <div className="panel-error">{error}</div>}
      {loading && <div className="muted">Loading orders…</div>}
      {!loading && orders.length === 0 && !error && (
        <div className="cart-empty"><p className="muted">No orders yet.</p></div>
      )}

      <ul className="order-list">
        {orders.map((o) => (
          <li key={o.id} className={`order-card ${openId === o.id ? 'open' : ''}`}>
            <button className="order-card-head" onClick={() => setOpenId(openId === o.id ? null : o.id)}>
              <div>
                <strong>{STATUS_LABEL[o.status] || o.status}</strong>
                <span className="muted"> · {new Date(o.created_at).toLocaleString()}</span>
              </div>
              <div className="order-card-total">{inr(o.total_amount)} · {o.item_count} item(s)</div>
            </button>
            {openId === o.id && (
              <div className="order-card-body">
                <ul>
                  {o.items.map((it) => (
                    <li key={it.id}>
                      {it.quantity}× {it.dish_name} — {it.restaurant_name} — {inr(it.line_total)}
                    </li>
                  ))}
                </ul>
                <div className="muted">
                  Items {inr(o.items_subtotal)} · Delivery {inr(o.delivery_fee)}
                </div>
              </div>
            )}
          </li>
        ))}
      </ul>
    </div>
  )
}
