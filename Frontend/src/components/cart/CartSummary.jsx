export default function CartSummary({ cart, inr, onCheckout }) {
  return (
    <div className="cart-summary">
      {cart.budget_exceeded && (
        <div className="budget-warning">
          This order exceeds your budget of {inr(cart.budget)}.
        </div>
      )}
      <div className="cart-summary-row"><span>Items</span><span>{inr(cart.items_subtotal)}</span></div>
      <div className="cart-summary-row"><span>Delivery fee</span><span>{inr(cart.delivery_fee)}</span></div>
      <div className="cart-summary-row cart-summary-total"><span>Grand total</span><span>{inr(cart.grand_total)}</span></div>
      <button className="btn-primary btn-block" onClick={onCheckout}>
        Review &amp; checkout
      </button>
      <p className="muted cart-hint">Checkout goes through the assistant's order preview and your explicit confirmation.</p>
    </div>
  )
}
