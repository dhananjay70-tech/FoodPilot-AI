import { useState } from 'react'
import Icon from '../ui/Icon'
import { DISHES } from '../../data/mockMenu'

const inr = (v) => `₹${v}`
const dishById = (id) => DISHES.find((d) => d.id === Number(id))

function bill(cart, coupon) {
  const subtotal = Object.entries(cart).reduce((s, [id, q]) => s + dishById(id).price * q, 0)
  const delivery = subtotal >= 299 ? 0 : 35
  let discount = 0
  if (coupon === 'PILOT50' && subtotal >= 199) discount = Math.min(100, Math.round(subtotal * 0.5))
  if (coupon === 'FIT120' && subtotal >= 349) discount = 120
  const taxes = Math.round((subtotal - discount) * 0.05)
  return { subtotal, delivery, discount, taxes, total: Math.max(0, subtotal - discount + delivery + taxes) }
}

const VALID_COUPONS = { PILOT50: 'PILOT50 (min ₹199)', FIT120: 'FIT120 (min ₹349)' }

// Slide-over cart drawer — local demo cart with promo codes + bill summary.
export default function CartDrawer({ open, cart, onClose, onQty, onClear, onPlaceOrder, onToast }) {
  const [coupon, setCoupon] = useState(null)
  const [promoInput, setPromoInput] = useState('')
  const [promoMsg, setPromoMsg] = useState('')

  const entries = Object.entries(cart)
  const totalItems = entries.reduce((s, [, q]) => s + q, 0)
  const b = bill(cart, coupon)

  function applyPromo(e) {
    e.preventDefault()
    const code = promoInput.trim().toUpperCase()
    if (VALID_COUPONS[code]) {
      setCoupon(code)
      setPromoMsg(`✓ Coupon ${code} applied!`)
    } else {
      setCoupon(null)
      setPromoMsg('Invalid code. Try PILOT50 or FIT120.')
    }
  }

  function placeOrder() {
    onPlaceOrder()
    onClear()
    setCoupon(null)
    setPromoInput('')
    setPromoMsg('')
  }

  return (
    <>
      <div className={`lp-backdrop ${open ? 'open' : ''}`} onClick={onClose} />
      <aside className={`lp-drawer ${open ? 'open' : ''}`} aria-hidden={!open}>
        <div className="lp-drawer-head">
          <div>
            <h3>Your Cart</h3>
            <p>{totalItems} item{totalItems === 1 ? '' : 's'} added</p>
          </div>
          <button className="lp-drawer-close" onClick={onClose} aria-label="Close cart"><Icon name="x" size={18} /></button>
        </div>

        <div className="lp-drawer-items">
          {entries.length === 0 && (
            <div className="lp-drawer-empty">
              <div className="lp-empty-icon"><Icon name="basket" size={30} /></div>
              <p><strong>Your cart is empty</strong></p>
              <p>Add tasty dishes from the menu to get started.</p>
            </div>
          )}
          {entries.map(([id, qty]) => {
            const d = dishById(id)
            return (
              <div key={id} className="lp-cart-item">
                <img src={d.img} alt={d.name} />
                <div className="lp-cart-item-info">
                  <p className="lp-cart-item-name">{d.name}</p>
                  <p className="lp-cart-item-price">{inr(d.price)} each</p>
                </div>
                <div className="lp-cart-item-right">
                  <div className="lp-stepper lp-stepper-sm">
                    <button onClick={() => onQty(d.id, -1)} aria-label="Decrease">−</button>
                    <span>{qty}</span>
                    <button onClick={() => onQty(d.id, 1)} aria-label="Increase">+</button>
                  </div>
                  <span className="lp-cart-item-total">{inr(d.price * qty)}</span>
                </div>
              </div>
            )
          })}
        </div>

        {entries.length > 0 && (
          <div className="lp-drawer-foot">
            <form className="lp-promo" onSubmit={applyPromo}>
              <input
                type="text"
                placeholder="Enter coupon (try PILOT50)"
                value={promoInput}
                onChange={(e) => setPromoInput(e.target.value)}
                aria-label="Coupon code"
              />
              <button type="submit">Apply</button>
            </form>
            {promoMsg && <p className={`lp-promo-msg ${coupon ? 'ok' : 'err'}`}>{promoMsg}</p>}

            <div className="lp-bill">
              <div className="lp-bill-row"><span>Item Total</span><span>{inr(b.subtotal)}</span></div>
              <div className="lp-bill-row"><span>Delivery Fee {b.delivery === 0 && <em>Free above ₹299</em>}</span><span>{b.delivery === 0 ? 'FREE' : inr(b.delivery)}</span></div>
              {b.discount > 0 && <div className="lp-bill-row lp-bill-discount"><span>Coupon Discount</span><span>-{inr(b.discount)}</span></div>}
              <div className="lp-bill-row"><span>Taxes &amp; Charges (5%)</span><span>{inr(b.taxes)}</span></div>
              <div className="lp-bill-row lp-bill-total"><span>To Pay</span><span>{inr(b.total)}</span></div>
            </div>

            <button className="lp-place-order" onClick={placeOrder}>
              Place Order • {inr(b.total)}
            </button>
            <p className="lp-drawer-note">Demo checkout — sign in to place real orders through FoodPilot AI.</p>
          </div>
        )}
      </aside>
    </>
  )
}
