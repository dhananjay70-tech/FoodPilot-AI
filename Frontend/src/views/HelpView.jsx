import { useCallback, useEffect, useState } from 'react'
import { listOrders } from '../services/orderService'
import { STATUS_LABELS } from '../lib/orders'

const inr = (v) => `₹${Number(v ?? 0).toFixed(2).replace(/\.00$/, '')}`
const ENDED = { delivered: 'Delivered', cancelled: 'Cancelled' }

const TOPICS = [
  ['How do I order?', 'Add dishes to your cart and check out, or ask the AI Agent. The agent shows the full total and places nothing until you approve it.'],
  ['Why was I asked to confirm twice?', 'Orders above ₹2,000 need two separate approvals. An agent order preview also expires after 5 minutes, so you may be shown a new one.'],
  ['How can I pay?', 'Cash on Delivery only. Online payments are not connected yet.'],
  ['Can I cancel an order?', 'Yes, while it is Placed or Confirmed. Open My Orders and choose “Ask assistant to cancel this order”.'],
  ['Why can’t I add a dish?', 'The restaurant may be closed, or the dish may not match your diet or allergen settings. Check Dietary Preferences.'],
  ['Why is voice not working?', 'Allow microphone access for this site in your browser settings. You can always type instead.'],
]

export default function HelpView({ onAskAgent, onNavigate }) {
  const [order, setOrder] = useState(undefined) // undefined: loading, null: none
  const [error, setError] = useState('')

  const load = useCallback(() => {
    setError('')
    listOrders({ limit: 1 })
      .then((data) => setOrder(data.items[0] || null))
      .catch((e) => setError(e.message))
  }, [])

  useEffect(() => { load() }, [load])

  return (
    <div className="account-view">
      <header className="view-header">
        <h1>Help &amp; support</h1>
        <p className="muted">Answers to common questions.</p>
      </header>

      <section className="account-section">
        <h2>Your latest order</h2>
        {error && <div className="panel-error">{error} <button className="link-btn" onClick={load}>Try again</button></div>}
        {order === undefined && !error && <div className="muted">Loading…</div>}
        {order === null && <p className="muted">You have not ordered yet.</p>}
        {order && (
          <div className="account-card">
            <div className="account-card-body">
              <strong>Order {order.id.slice(0, 8)} · {inr(order.total_amount)} · {STATUS_LABELS[order.status] || ENDED[order.status]}</strong>
              <span className="muted">{new Date(order.created_at).toLocaleString()}</span>
              <span>{order.items.map((i) => `${i.quantity}× ${i.dish_name}`).join(', ')}</span>
              <div className="account-actions">
                <button className="link-btn" onClick={() => onAskAgent(`What is the status of order ${order.id}?`)}>Ask about this order</button>
                {['placed', 'confirmed'].includes(order.status) && (
                  <button className="link-btn" onClick={() => onAskAgent(`Please cancel order ${order.id}.`)}>Cancel this order</button>
                )}
                <button className="link-btn" onClick={() => onNavigate('orders')}>All orders</button>
              </div>
            </div>
          </div>
        )}
      </section>

      <div className="help-list">
        {TOPICS.map(([q, a]) => (
          <details key={q}>
            <summary>{q}</summary>
            <p>{a}</p>
          </details>
        ))}
      </div>

      <div className="account-notice">
        <span className="account-tag">Coming soon</span>
        <p>Chat or call with a human support team.</p>
      </div>
    </div>
  )
}
