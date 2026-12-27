import CouponBox from './CouponBox'

export default function CartSummary({ cart, inr, onCheckout, checkoutLabel = 'Review & checkout', checkoutHint = "Checkout goes through the assistant's order preview and your explicit confirmation." }) {
  return (
    <div className="cart-summary">
      {cart.budget_exceeded && (
        <div className="budget-warning">
          This order exceeds your budget of {inr(cart.budget)}.
        </div>
      )}
      {cart.restaurant_subtotals?.length > 0 && (
        <div className="cart-rest-subtotals">
          {cart.restaurant_subtotals.map((s) => (
            <div className="cart-summary-row" key={s.restaurant_id}>
              <span>{s.restaurant_name}</span>
              <span>{inr(s.subtotal)}</span>
            </div>
          ))}
        </div>
      )}
      <div className="cart-summary-row"><span>Items</span><span>{inr(cart.items_subtotal)}</span></div>
      <div className="cart-summary-row"><span>Delivery fee</span><span>{inr(cart.delivery_fee)}</span></div>
      {Number(cart.discount_amount) > 0 && (
        <div className="cart-summary-row cart-discount"><span>Discount ({cart.coupon.code})</span><span>−{inr(cart.discount_amount)}</span></div>
      )}
      <CouponBox />
      <div className="cart-summary-row cart-summary-total"><span>Grand total</span><span>{inr(cart.grand_total)}</span></div>
      <button className="btn-primary btn-block" onClick={onCheckout}>
        {checkoutLabel}
      </button>
      <p className="muted cart-hint">{checkoutHint}</p>
    </div>
  )
}
