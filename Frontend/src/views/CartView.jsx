import CartPanel from '../components/cart/CartPanel'

// Full-page cart. Checkout still routes through the agent's confirmation
// flow — the parent passes onCheckout which sends the preview request.
export default function CartView({ onCheckout }) {
  return (
    <div className="cart-view">
      <header className="view-header">
        <h1>Your cart</h1>
        <p className="muted">Review items, quantities and totals — all prices are server-calculated.</p>
      </header>
      <CartPanel
        onCheckout={onCheckout}
        checkoutLabel="Proceed to checkout"
        checkoutHint="Review your delivery address and payment method to place the order."
      />
    </div>
  )
}
