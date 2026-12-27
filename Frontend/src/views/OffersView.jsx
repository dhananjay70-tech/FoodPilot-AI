import { useCallback, useEffect, useState } from 'react'
import { useCart } from '../context/CartContext'
import { listOffers } from '../services/cartService'

const inr = (v) => `₹${Number(v ?? 0).toFixed(2).replace(/\.00$/, '')}`
const day = (v) => new Date(v).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
const amount = (o) => (o.discount_type === 'percent'
  ? `${Number(o.value)}% off${o.max_discount ? ` up to ${inr(o.max_discount)}` : ''}`
  : `${inr(o.value)} off`)

export default function OffersView({ onNavigate }) {
  const { cart, applyCoupon } = useCart()
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState('')
  const [note, setNote] = useState(null) // { code, ok, text }

  const load = useCallback(async () => {
    setError('')
    try { setData(await listOffers()) } catch (e) { setError(e.message) }
  }, [])

  // eligibility depends on what is in the cart
  useEffect(() => { load() }, [load, cart.items_subtotal, cart.coupon?.code])

  async function apply(code) {
    setBusy(code); setNote(null)
    try {
      await applyCoupon(code)
      setNote({ code, ok: true, text: `${code} applied to your cart.` })
    } catch (e) {
      setNote({ code, ok: false, text: e.message })
    } finally {
      setBusy('')
    }
  }

  return (
    <div className="account-view">
      <header className="view-header">
        <h1>Offers &amp; rewards</h1>
        <p className="muted">Coupons apply to the items in your cart, not the delivery fee.</p>
      </header>

      {error && <div className="panel-error">{error} <button className="link-btn" onClick={load}>Try again</button></div>}
      {!data && !error && <div className="muted">Loading offers…</div>}

      {data && (
        <section className="account-section">
          <h2>Available offers</h2>
          {data.offers.length === 0 && <div className="cart-empty"><p className="muted">No offers are available right now.</p></div>}
          <ul className="account-list">
            {data.offers.map((o) => {
              const applied = cart.coupon?.code === o.code
              return (
                <li key={o.code} className="account-card">
                  <div className="account-card-body">
                    <strong><span className="account-tag">{o.code}</span> {amount(o)}</strong>
                    <span>{o.description}</span>
                    <span className="muted">
                      {Number(o.min_order_amount) > 0 ? `Minimum items total ${inr(o.min_order_amount)}` : 'No minimum'}
                      {o.expires_at && ` · valid until ${day(o.expires_at)}`}
                    </span>
                    {!o.eligible && <span className="muted">{o.reason}</span>}
                    <div className="account-actions">
                      {applied
                        ? <button className="link-btn" onClick={() => onNavigate('cart')}>Applied · view cart</button>
                        : <button className="btn-ghost btn-small" disabled={!o.eligible || busy !== ''} onClick={() => apply(o.code)}>{busy === o.code ? 'Applying…' : 'Apply to cart'}</button>}
                    </div>
                    {note?.code === o.code && <div className={note.ok ? 'panel-success' : 'panel-error'} role="status">{note.text}</div>}
                  </div>
                </li>
              )
            })}
          </ul>
        </section>
      )}

      {data && data.history.length > 0 && (
        <section className="account-section">
          <h2>Your savings</h2>
          <ul className="account-list">
            {data.history.map((h) => (
              <li key={h.order_id} className="account-card">
                <div className="account-card-body">
                  <strong>{h.code} · {h.order_status === 'cancelled' ? 'order cancelled' : `saved ${inr(h.discount_amount)}`}</strong>
                  <span className="muted">Order {h.order_id.slice(0, 8)} · {day(h.created_at)}</span>
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}

      <p className="muted">FoodPilot has no reward points or cashback programme.</p>
    </div>
  )
}
