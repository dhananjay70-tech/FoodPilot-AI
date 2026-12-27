import { useState } from 'react'
import { useCart } from '../../context/CartContext'

const inr = (v) => `₹${Number(v ?? 0).toFixed(2).replace(/\.00$/, '')}`

// Apply or remove the cart's coupon. The server decides whether it qualifies
// and how much it takes off.
export default function CouponBox() {
  const { cart, applyCoupon, removeCoupon } = useCart()
  const [code, setCode] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function run(action) {
    setBusy(true); setError('')
    try {
      await action()
      setCode('')
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="coupon-box">
      {cart.coupon ? (
        <div className="coupon-applied">
          <span><strong>{cart.coupon.code}</strong> · {cart.coupon.description}</span>
          <button type="button" className="link-btn" disabled={busy} onClick={() => run(removeCoupon)}>Remove</button>
        </div>
      ) : (
        <form className="co-offer" onSubmit={(e) => { e.preventDefault(); run(() => applyCoupon(code)) }}>
          <input value={code} onChange={(e) => { setCode(e.target.value); setError('') }} placeholder="Coupon code" aria-label="Coupon code" maxLength={40} />
          <button type="submit" className="btn-ghost" disabled={busy || !code.trim()}>{busy ? 'Checking…' : 'Apply'}</button>
        </form>
      )}
      {cart.coupon && !cart.coupon_error && <div className="panel-success" role="status">Coupon applied. You save {inr(cart.discount_amount)}.</div>}
      {cart.coupon_error && <div className="panel-error" role="alert">{cart.coupon_error}</div>}
      {error && <div className="panel-error" role="alert">{error}</div>}
    </div>
  )
}
