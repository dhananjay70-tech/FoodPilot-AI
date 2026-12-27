import { useCallback, useEffect, useState } from 'react'
import { listOrders } from '../services/orderService'
import { reorder } from '../services/accountService'
import { useCart } from '../context/CartContext'
import OrderTimeline from '../components/orders/OrderTimeline'
import '../agent.css'

const inr = (v) => `₹${Number(v ?? 0).toFixed(2).replace(/\.00$/, '')}`

const STATUS_LABEL = {
  placed: 'Placed', confirmed: 'Confirmed', preparing: 'Preparing',
  out_for_delivery: 'Out for delivery', delivered: 'Delivered', cancelled: 'Cancelled',
}

// My Orders — real order history from GET /api/v1/orders. Cancellation is
// delegated to the agent/MCP flow (cancel_order requires explicit user
// intent), so eligible orders get an "Ask assistant" shortcut.
const CANCELLABLE = ['placed', 'confirmed']

export default function OrdersView({ onAskAgent, onNavigate }) {
  const { refresh } = useCart()
  const [reordering, setReordering] = useState(null) // order id in flight
  const [result, setResult] = useState(null) // { orderId, added, skipped, error }
  const [orders, setOrders] = useState([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [openId, setOpenId] = useState(null)

  const load = useCallback(async (offset = 0) => {
    setLoading(true); setError('')
    try {
      const data = await listOrders({ limit: 20, offset })
      setOrders((list) => (offset ? [...list, ...data.items] : data.items))
      setTotal(data.total)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { load() }, [load])

  // fills the cart only; ordering still goes through checkout
  async function orderAgain(orderId) {
    setReordering(orderId); setResult(null)
    try {
      const data = await reorder(orderId)
      setResult({ orderId, added: data.added, skipped: data.skipped })
      await refresh()
    } catch (e) {
      setResult({ orderId, added: [], skipped: [], error: e.message })
    } finally {
      setReordering(null)
    }
  }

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
                <OrderTimeline status={o.status} />
                <ul>
                  {o.items.map((it) => (
                    <li key={it.id}>
                      {it.quantity}× {it.dish_name} — {it.restaurant_name} — {inr(it.line_total)}
                    </li>
                  ))}
                </ul>
                <div className="muted">
                  Items {inr(o.items_subtotal)} · Delivery {inr(o.delivery_fee)}
                  {Number(o.discount_amount) > 0 && ` · Discount −${inr(o.discount_amount)} (${o.coupon_code})`}
                </div>
                <div className="order-actions">
                  <button className="btn-primary btn-small" onClick={() => orderAgain(o.id)} disabled={reordering !== null}>
                    {reordering === o.id ? 'Adding…' : 'Reorder'}
                  </button>
                  <span className="muted">Adds these dishes to your cart at today’s prices.</span>
                </div>
                {result?.orderId === o.id && (
                  <div role="status">
                    {result.error && <div className="panel-error">{result.error}</div>}
                    {result.added.length > 0 && (
                      <div className="panel-success">
                        Added to your cart: {result.added.join(', ')}.{' '}
                        <button className="link-btn" onClick={() => onNavigate('cart')}>View cart</button>
                      </div>
                    )}
                    {result.skipped.length > 0 && (
                      <div className="panel-error">
                        Not added: {result.skipped.map((s) => `${s.name} (${s.reason})`).join('; ')}
                      </div>
                    )}
                  </div>
                )}
                {CANCELLABLE.includes(o.status) && onAskAgent && (
                  <button
                    className="link-btn"
                    onClick={() => onAskAgent(`Please cancel order ${o.id}.`)}
                  >
                    Ask assistant to cancel this order
                  </button>
                )}
              </div>
            )}
          </li>
        ))}
      </ul>

      {orders.length > 0 && orders.length < total && (
        <div className="list-more">
          <span className="muted">Showing {orders.length} of {total}</span>
          <button className="btn-ghost" disabled={loading} onClick={() => load(orders.length)}>Load more</button>
        </div>
      )}
    </div>
  )
}
