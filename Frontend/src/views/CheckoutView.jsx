import { useEffect, useState } from 'react'
import Icon from '../components/ui/Icon'
import { useCart } from '../context/CartContext'
import { useAuth } from '../context/AuthContext'
import { checkout, paymentMethods } from '../services/orderService'
import { updateProfile } from '../services/profileService'
import { listAddresses, setDefaultAddress } from '../services/accountService'
import CouponBox from '../components/cart/CouponBox'

const inr = (v) => `₹${Number(v ?? 0).toFixed(2).replace(/\.00$/, '')}`

// availability comes from the server; until it answers, only COD is offered
const PAYMENT_METHODS = [
  { id: 'upi', label: 'UPI', hint: 'GPay, PhonePe, Paytm & more' },
  { id: 'card', label: 'Credit / Debit card', hint: 'Visa, Mastercard, RuPay' },
  { id: 'netbanking', label: 'Net banking', hint: 'All major banks' },
  { id: 'cod', label: 'Cash on Delivery', hint: 'Pay when your order arrives' },
]

// pf7 §4–5 — checkout: delivery address, order summary, offers and payment
// method sections, then order placement via the real POST /orders contract.
// No payment gateway exists, so online payments are shown but honestly
// marked unavailable — nothing is simulated.
export default function CheckoutView({ onDone, onTrackOrder, onContinue }) {
  const { cart, refresh } = useCart()
  const { user, refreshUser } = useAuth()
  const profile = user?.profile || {}

  const [address, setAddress] = useState(profile.address || '')
  const [addressSaved, setAddressSaved] = useState(false)
  const [addressBusy, setAddressBusy] = useState(false)
  const [addressError, setAddressError] = useState('')

  const [payment, setPayment] = useState('cod')
  const [availableIds, setAvailableIds] = useState(['cod'])
  const [placing, setPlacing] = useState(false)
  const [placeError, setPlaceError] = useState('')
  const [placedOrder, setPlacedOrder] = useState(null)

  useEffect(() => {
    paymentMethods()
      .then((data) => setAvailableIds(data.methods.filter((m) => m.available).map((m) => m.id)))
      .catch(() => { /* COD stays available */ })
  }, [])

  const [savedAddresses, setSavedAddresses] = useState([])
  useEffect(() => {
    listAddresses().then(setSavedAddresses).catch(() => { /* typing an address still works */ })
  }, [])

  async function deliverTo(choice) {
    setAddressBusy(true); setAddressError(''); setAddressSaved(false)
    try {
      await setDefaultAddress(choice.id)
      setAddress(choice.address_line)
      setSavedAddresses(await listAddresses())
      await refreshUser()
    } catch (e) {
      setAddressError(e.message)
    } finally {
      setAddressBusy(false)
    }
  }

  const deliveryLine = [profile.locality, profile.city].filter(Boolean).join(', ')

  async function saveAddress() {
    setAddressBusy(true); setAddressError(''); setAddressSaved(false)
    try {
      await updateProfile({ address: address.trim() || null })
      setAddressSaved(true)
    } catch (e) {
      setAddressError(e.message)
    } finally {
      setAddressBusy(false)
    }
  }

  async function placeOrder() {
    setPlacing(true); setPlaceError('')
    try {
      // the server refuses if the total is no longer the one on screen
      const order = await checkout(payment, cart.grand_total)
      setPlacedOrder(order)
      await refresh() // cart is cleared server-side by place_order
    } catch (e) {
      setPlaceError(e.message)
      await refresh()
    } finally {
      setPlacing(false)
    }
  }

  if (placedOrder) {
    return (
      <div className="checkout-view">
        <div className="co-confirm">
          <div className="co-confirm-badge"><Icon name="check" size={30} strokeWidth={2.4} /></div>
          <h1>Order placed!</h1>
          <p className="muted">
            Order <strong>{placedOrder.id?.slice(0, 8)}</strong> · status:{' '}
            <strong>{placedOrder.status}</strong>
            {payment === 'cod' && ' · Cash on Delivery'}
          </p>
          <div className="co-confirm-card">
            {placedOrder.restaurant_subtotals?.map((s) => (
              <div className="cart-summary-row" key={s.restaurant_id}>
                <span>{s.restaurant_name}</span>
                <span>{inr(s.subtotal)}</span>
              </div>
            ))}
            <div className="cart-summary-row"><span>Items</span><span>{inr(placedOrder.items_subtotal)}</span></div>
            <div className="cart-summary-row"><span>Delivery fee</span><span>{inr(placedOrder.delivery_fee)}</span></div>
            {Number(placedOrder.discount_amount) > 0 && (
              <div className="cart-summary-row cart-discount"><span>Discount ({placedOrder.coupon_code})</span><span>−{inr(placedOrder.discount_amount)}</span></div>
            )}
            <div className="cart-summary-row cart-summary-total"><span>Total paid at delivery</span><span>{inr(placedOrder.total_amount)}</span></div>
          </div>
          <ul className="co-confirm-items muted">
            {placedOrder.items.map((i) => (
              <li key={i.id}>{i.quantity} × {i.dish_name} <span>{inr(i.line_total)}</span></li>
            ))}
          </ul>
          <div className="co-confirm-actions">
            <button className="btn-primary" onClick={onTrackOrder}>Track Order</button>
            <button className="btn-ghost" onClick={onContinue}>Continue Exploring Food</button>
          </div>
        </div>
      </div>
    )
  }

  if (cart.item_count === 0) {
    return (
      <div className="checkout-view">
        <div className="co-empty">
          <h1>Nothing to check out</h1>
          <p className="muted">Your cart is empty — add some dishes first.</p>
          <button className="btn-primary" onClick={onContinue}>Explore food</button>
        </div>
      </div>
    )
  }

  return (
    <div className="checkout-view">
      <header className="view-header">
        <h1>Checkout</h1>
        <p className="muted">Review your delivery details, order and payment method.</p>
      </header>

      {/* Step 1 — Delivery address */}
      <section className="co-section">
        <h2 className="co-step"><span className="co-step-num">1</span> Delivery address</h2>
        <div className="co-address">
          <div className="co-address-pin"><Icon name="navigation" size={16} /></div>
          <div className="co-address-body">
            {address.trim() ? (
              <>
                <strong>{address.trim()}</strong>
                {deliveryLine && <div className="muted">{deliveryLine}</div>}
              </>
            ) : (
              <span className="muted">No saved address — add one below so the restaurant knows where to deliver.</span>
            )}
            {savedAddresses.length > 0 && (
              <div className="co-saved-list" aria-label="Saved addresses">
                {savedAddresses.map((a) => (
                  <button key={a.id} className={`btn-ghost btn-small ${a.is_default ? 'is-selected' : ''}`} aria-pressed={a.is_default} onClick={() => deliverTo(a)} disabled={addressBusy}>
                    {a.is_default ? '✓ ' : ''}{a.label}
                  </button>
                ))}
              </div>
            )}
            <div className="co-address-edit">
              <input
                type="text"
                placeholder="Flat / building, street, landmark…"
                value={address}
                onChange={(e) => { setAddress(e.target.value); setAddressSaved(false) }}
                aria-label="Delivery address"
              />
              <button className="btn-ghost btn-small" onClick={saveAddress} disabled={addressBusy || !address.trim()}>
                {addressBusy ? 'Saving…' : addressSaved ? 'Saved ✓' : 'Save address'}
              </button>
            </div>
            {addressError && <div className="panel-error">{addressError}</div>}
            {addressSaved && <div className="co-saved muted">Address saved to your profile.</div>}
          </div>
        </div>
        <p className="muted co-note">Delivery instructions aren't stored by the backend yet, so they aren't collected here.</p>
      </section>

      {/* Step 2 — Order summary */}
      <section className="co-section">
        <h2 className="co-step"><span className="co-step-num">2</span> Order summary</h2>
        <div className="co-summary-card">
          {cart.restaurant_subtotals?.map((s) => (
            <div className="co-rest-block" key={s.restaurant_id}>
              <div className="co-rest-name">{s.restaurant_name}</div>
              {cart.items.filter((i) => i.restaurant_id === s.restaurant_id).map((i) => (
                <div className="cart-summary-row" key={i.id}>
                  <span>{i.quantity} × {i.dish_name}</span>
                  <span>{inr(i.line_total)}</span>
                </div>
              ))}
            </div>
          ))}
          <div className="cart-summary-row"><span>Item total</span><span>{inr(cart.items_subtotal)}</span></div>
          <div className="cart-summary-row"><span>Delivery fee</span><span>{inr(cart.delivery_fee)}</span></div>
          {Number(cart.discount_amount) > 0 && (
            <div className="cart-summary-row cart-discount"><span>Discount ({cart.coupon.code})</span><span>−{inr(cart.discount_amount)}</span></div>
          )}
          <div className="cart-summary-row cart-summary-total"><span>To pay</span><span>{inr(cart.grand_total)}</span></div>
          <p className="muted co-note">All prices are calculated by the server. Taxes aren't itemized by the backend.</p>
        </div>
      </section>

      {/* Step 3 — Offers */}
      <section className="co-section">
        <h2 className="co-step"><span className="co-step-num">3</span> Offers</h2>
        <CouponBox />
      </section>

      {/* Step 4 — Payment method */}
      <section className="co-section">
        <h2 className="co-step"><span className="co-step-num">4</span> Payment method</h2>
        <div className="co-pay-grid" role="radiogroup" aria-label="Payment method">
          {PAYMENT_METHODS.map((method) => ({ ...method, available: availableIds.includes(method.id) })).map((m) => (
            <button
              key={m.id}
              role="radio"
              aria-checked={payment === m.id}
              className={`co-pay-card ${payment === m.id ? 'is-selected' : ''} ${m.available ? '' : 'is-disabled'}`}
              onClick={() => m.available && setPayment(m.id)}
              disabled={!m.available}
            >
              <span className="co-pay-radio" aria-hidden>{payment === m.id && <i />}</span>
              <span className="co-pay-text">
                <strong>{m.label}</strong>
                <span className="muted">{m.available ? m.hint : 'Coming soon'}</span>
              </span>
              {!m.available && <Icon name="lock" size={14} className="co-pay-lock" />}
            </button>
          ))}
        </div>
        <p className="muted co-note">
          Online payments are not currently available, because no payment gateway is connected.
          Cash on Delivery places a real order; nothing is charged online.
        </p>
      </section>

      {(placeError || cart.delivery_error) && (
        <div className="panel-error co-place-error">{placeError || cart.delivery_error}</div>
      )}

      <div className="co-place">
        <div className="co-place-total">
          <span className="muted">{cart.item_count} item{cart.item_count === 1 ? '' : 's'}</span>
          <strong>{inr(cart.grand_total)}</strong>
        </div>
        <button className="btn-primary btn-large" onClick={placeOrder} disabled={placing || Boolean(cart.delivery_error)}>
          {placing ? 'Placing order…' : `Place order · ${inr(cart.grand_total)}`}
        </button>
      </div>
    </div>
  )
}
