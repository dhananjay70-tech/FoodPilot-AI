import { useState } from 'react'
import Icon from '../ui/Icon'
import { SA_UPSELLS } from '../../data/mockSuperApp'

const inr = (v) => `₹${v}`
const COUPONS = ['PILOT50', 'FIT120', 'FREEDEL']
const VALID = new Set(COUPONS)

function bill(cart, coupon, tip) {
  const subtotal = Object.values(cart).reduce((s, x) => s + x.price * x.qty, 0)
  let delFee = subtotal >= 299 ? 0 : 35
  let disc = 0
  if (coupon === 'PILOT50' && subtotal >= 199) disc = Math.min(100, Math.round(subtotal * 0.5))
  else if (coupon === 'FIT120' && subtotal >= 349) disc = 120
  else if (coupon === 'FREEDEL') { delFee = 0; disc = 35 }
  const gst = Math.round(subtotal * 0.05)
  return { subtotal, delFee, gst, disc, tip, total: Math.max(0, subtotal - disc + delFee + 6 + gst + tip) }
}

// Slide-over cart drawer: items, upsell, coupons, tip chips, bill, checkout.
export function SACartDrawer({ open, cart, coupon, tip, onClose, onQty, onApplyCoupon, onSetTip, onAddUpsell, onPlaceOrder }) {
  const [input, setInput] = useState('')
  const entries = Object.entries(cart)
  const count = entries.reduce((s, [, x]) => s + x.qty, 0)
  const b = bill(cart, coupon, tip)

  function submitCoupon(e) {
    e.preventDefault()
    const c = input.trim().toUpperCase()
    if (VALID.has(c)) onApplyCoupon(c)
    else onApplyCoupon(null, 'Invalid coupon. Try PILOT50, FIT120, or FREEDEL.')
  }

  return (
    <>
      <div className={`sa-backdrop ${open ? 'open' : ''}`} onClick={onClose} />
      <aside className={`sa-drawer ${open ? 'open' : ''}`}>
        <div className="sa-drawer-head">
          <div>
            <h3>Your Cart</h3>
            <p>{count ? `${count} item(s) added` : 'Your cart is empty'}</p>
          </div>
          <button className="sa-icon-btn" onClick={onClose} aria-label="Close cart"><Icon name="x" size={17} /></button>
        </div>

        <div className="sa-drawer-body">
          <div className="sa-cart-items">
            {count === 0 && (
              <div className="sa-cart-empty">
                <Icon name="basket" size={36} className="sa-cart-empty-icon" />
                <p><strong>Your cart is empty</strong></p>
                <p>Add delicious dishes to start checkout.</p>
              </div>
            )}
            {entries.map(([id, item]) => (
              <div key={id} className="sa-cart-item">
                <span className={`sa-veg-dot ${item.isVeg ? 'veg' : 'nonveg'}`} />
                <div className="sa-cart-item-info">
                  <p>{item.name}</p>
                  <small>{inr(item.price)}</small>
                </div>
                <div className="sa-cart-item-right">
                  <div className="sa-stepper sa-stepper-sm">
                    <button onClick={() => onQty(id, -1)}>−</button>
                    <span>{item.qty}</span>
                    <button onClick={() => onQty(id, 1)}>+</button>
                  </div>
                  <span className="sa-cart-line-total">{inr(item.price * item.qty)}</span>
                </div>
              </div>
            ))}
          </div>

          {count > 0 && (
            <>
              <div className="sa-upsell">
                <p>Complete your meal</p>
                <div className="sa-upsell-row">
                  {SA_UPSELLS.map((u) => (
                    <div key={u.id} className="sa-upsell-item">
                      <img src={u.img} alt={u.name} />
                      <div>
                        <p>{u.name}</p>
                        <small>{inr(u.price)}</small>
                      </div>
                      <button className="sa-upsell-add" onClick={() => onAddUpsell(u)}>+</button>
                    </div>
                  ))}
                </div>
              </div>

              <div className="sa-coupon-zone">
                <form className="sa-coupon-form" onSubmit={submitCoupon}>
                  <input
                    placeholder="Enter coupon code"
                    value={input}
                    onChange={(e) => setInput(e.target.value)}
                  />
                  <button type="submit">Apply</button>
                </form>
                <div className="sa-coupon-chips">
                  {COUPONS.map((c) => (
                    <button
                      key={c}
                      className={coupon === c ? 'on' : ''}
                      onClick={() => { onApplyCoupon(c); setInput(c) }}
                    >{c}</button>
                  ))}
                </div>
              </div>

              <div className="sa-tip-zone">
                <p>Tip your delivery partner</p>
                <div className="sa-tip-row">
                  {[0, 20, 30, 50].map((t) => (
                    <button
                      key={t}
                      className={`sa-tip-btn ${tip === t ? 'active' : ''}`}
                      onClick={() => onSetTip(t)}
                    >{t === 0 ? 'None' : `₹${t}`}</button>
                  ))}
                </div>
              </div>

              <div className="sa-bill">
                <p className="sa-bill-title">Bill Details</p>
                <div className="sa-bill-row"><span>Item Total</span><span>{inr(b.subtotal)}</span></div>
                <div className="sa-bill-row"><span>Delivery Fee</span><span>{b.delFee === 0 ? 'FREE' : inr(b.delFee)}</span></div>
                <div className="sa-bill-row"><span>Platform Fee</span><span>₹6</span></div>
                <div className="sa-bill-row"><span>GST (5%)</span><span>{inr(b.gst)}</span></div>
                {b.tip > 0 && <div className="sa-bill-row"><span>Partner Tip</span><span>{inr(b.tip)}</span></div>}
                {b.disc > 0 && <div className="sa-bill-row sa-bill-disc"><span>Coupon Discount</span><span>-{inr(b.disc)}</span></div>}
                <div className="sa-bill-row sa-bill-total"><span>To Pay</span><span>{inr(b.total)}</span></div>
              </div>
            </>
          )}
        </div>

        {count > 0 && (
          <div className="sa-drawer-foot">
            <button className="sa-place-order" onClick={onPlaceOrder}>
              Place Order • {inr(b.total)}
            </button>
            <p className="sa-drawer-note">Demo checkout — mock cart inside the super-app view.</p>
          </div>
        )}
      </aside>
    </>
  )
}

// Full live tracker modal with mini SVG map.
export function TrackerModal({ open, order, onClose, onToast }) {
  if (!open || !order) return null
  return (
    <div className="sa-modal-backdrop" onClick={onClose}>
      <div className="sa-tracker" onClick={(e) => e.stopPropagation()}>
        <div className="sa-tracker-head">
          <div>
            <span className="sa-status delivered">Live GPS Tracking</span>
            <h3>{order.id}</h3>
            <p>{order.restaurant} • Arriving in {order.eta} mins</p>
          </div>
          <button className="sa-icon-btn" onClick={onClose} aria-label="Close tracker"><Icon name="x" size={16} /></button>
        </div>
        <div className="sa-map">
          <svg viewBox="0 0 360 120" className="sa-map-svg">
            <path d="M 30 90 Q 120 15, 190 60 T 330 35" fill="none" stroke="#cbd5e1" strokeWidth="6" strokeLinecap="round" />
            <path d="M 30 90 Q 120 15, 190 60 T 330 35" fill="none" stroke="#FC8019" strokeWidth="4" strokeDasharray="8 6" className="sa-route-anim" strokeLinecap="round" />
            <circle cx="30" cy="90" r="8" fill="#1C1C1C" />
            <circle cx="205" cy="58" r="10" fill="#FC8019" />
            <circle cx="205" cy="58" r="18" fill="#FC8019" opacity="0.22" />
            <circle cx="330" cy="35" r="8" fill="#0F8A65" />
            <text x="30" y="112" textAnchor="middle" fontSize="9" fontWeight="700" fill="#1C1C1C">Kitchen</text>
            <text x="205" y="34" textAnchor="middle" fontSize="9" fontWeight="800" fill="#FC8019">Rajesh K.</text>
            <text x="325" y="56" textAnchor="middle" fontSize="9" fontWeight="700" fill="#0F8A65">Home</text>
          </svg>
        </div>
        <div className="sa-otp-box">
          <span>Share OTP with rider</span>
          <strong>{order.otp}</strong>
        </div>
        <button className="sa-call-btn" onClick={() => onToast('Calling Rajesh K. (4.9★)...')}>
          <Icon name="phone" size={14} /> Call Delivery Partner
        </button>
      </div>
    </div>
  )
}

// Toast.
export function SAToast({ toast }) {
  if (!toast) return null
  return (
    <div className="sa-toast" role="status">
      <Icon name="checkCircle" size={15} className="sa-icon-green" /> {toast}
    </div>
  )
}
