import { useState } from 'react'
import { useCart } from '../../context/CartContext'
import Icon from '../ui/Icon'
import CartItem from './CartItem'
import CartSummary from './CartSummary'

const inr = (v) => `₹${Number(v ?? 0).toFixed(2).replace(/\.00$/, '')}`

export default function CartPanel({ onCheckout, checkoutLabel, checkoutHint }) {
  const { cart, loading, error, changeQuantity, removeItem, clear } = useCart()
  const [busyId, setBusyId] = useState(null)

  async function act(id, fn) {
    setBusyId(id)
    try { await fn() } finally { setBusyId(null) }
  }

  return (
    <aside className="cart-panel" aria-label="Your cart">
      <div className="cart-panel-head">
        <h2>Your cart</h2>
        {cart.item_count > 0 && (
          <button className="link-btn" onClick={() => act('all', clear)} disabled={busyId === 'all'}>
            Clear
          </button>
        )}
      </div>

      {error && <div className="panel-error">{error}</div>}
      {cart.delivery_error && <div className="panel-error">{cart.delivery_error}</div>}
      {loading && cart.items.length === 0 && <div className="muted">Loading cart…</div>}

      {!loading && cart.items.length === 0 && !error && (
        <div className="cart-empty">
          <div className="cart-empty-icon" aria-hidden><Icon name="basket" size={34} strokeWidth={1.6} /></div>
          <p>Your cart is empty.</p>
          <p className="muted">Ask the assistant to find food and add it here.</p>
        </div>
      )}

      <ul className="cart-items">
        {cart.items.map((item) => (
          <CartItem
            key={item.id}
            item={item}
            busy={busyId === item.id}
            onQty={(q) => act(item.id, () => changeQuantity(item.id, q))}
            onRemove={() => act(item.id, () => removeItem(item.id))}
          />
        ))}
      </ul>

      {cart.items.length > 0 && (
        <CartSummary
          cart={cart}
          inr={inr}
          onCheckout={onCheckout}
          checkoutLabel={checkoutLabel}
          checkoutHint={checkoutHint}
        />
      )}
    </aside>
  )
}
