import Icon from '../ui/Icon'

// Success banner shown after a placed order (from the agent response or
// the orders API). Renders only real backend data.
export default function OrderConfirmation({ order }) {
  if (!order) return null
  return (
    <div className="order-confirmation" role="status">
      <div className="order-confirmation-badge"><Icon name="check" size={16} strokeWidth={2.6} /></div>
      <div>
        <strong>Order placed</strong>
        <div className="muted">
          {order.status} · ₹{order.total_amount ?? order.total} · {order.item_count ?? ''} item(s)
        </div>
      </div>
    </div>
  )
}
