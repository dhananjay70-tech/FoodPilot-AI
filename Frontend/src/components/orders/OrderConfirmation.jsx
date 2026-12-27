import Icon from '../ui/Icon'
import OrderTimeline from './OrderTimeline'
import { inr, STATUS_LABEL } from '../../lib/format'

// Placed / tracked / cancelled order card. Renders only real backend data;
// `justPlaced` is set only when the server reports it created the order now.
export default function OrderConfirmation({ order, justPlaced, onViewOrders }) {
  if (!order) return null
  const cancelled = order.status === 'cancelled'
  return (
    <section className={`order-card-ui ${justPlaced ? 'is-success' : ''}`} role="status">
      <header className="ocu-head">
        <span className={`ocu-badge ${cancelled ? 'is-bad' : 'is-ok'}`}>
          <Icon name={cancelled ? 'x' : 'check'} size={16} strokeWidth={2.6} />
        </span>
        <div>
          <strong>{justPlaced ? 'Order placed' : cancelled ? 'Order cancelled' : 'Order status'}</strong>
          <span>#{order.id.slice(0, 8)} · {STATUS_LABEL[order.status] || order.status}</span>
        </div>
      </header>
      <OrderTimeline status={order.status} />
      <ul className="ocu-lines">
        {order.items.map((item, i) => (
          <li key={i}>
            <span className="ocu-qty">{item.quantity}×</span>
            <span className="ocu-name">
              {item.name}
              {item.restaurant_name && <small>{item.restaurant_name}</small>}
            </span>
            <span>{inr(item.line_total)}</span>
          </li>
        ))}
      </ul>
      <dl className="ocu-totals">
        <div><dt>Subtotal</dt><dd>{inr(order.items_subtotal)}</dd></div>
        <div><dt>Delivery fee</dt><dd>{inr(order.delivery_fee)}</dd></div>
        {Number(order.discount_amount) > 0 && <div><dt>Discount ({order.coupon_code})</dt><dd>−{inr(order.discount_amount)}</dd></div>}
        <div className="ocu-grand"><dt>Total</dt><dd>{inr(order.total_amount)}</dd></div>
      </dl>
      {onViewOrders && <button className="btn-ghost btn-block" onClick={onViewOrders}>View in My Orders</button>}
    </section>
  )
}
