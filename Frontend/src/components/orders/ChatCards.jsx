import Icon from '../ui/Icon'
import { inr, STATUS_LABEL } from '../../lib/format'

// Cards for what the assistant's tools returned. Only real backend data.

function Lines({ items }) {
  return (
    <ul className="ocu-lines">
      {items.map((item, i) => (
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
  )
}

function Head({ icon, title, sub }) {
  return (
    <header className="ocu-head">
      <span className="ocu-badge is-plain"><Icon name={icon} size={16} strokeWidth={2.2} /></span>
      <div>
        <strong>{title}</strong>
        <span>{sub}</span>
      </div>
    </header>
  )
}

export function CartCard({ cart, onViewCart }) {
  const count = cart.items.reduce((n, item) => n + item.quantity, 0)
  return (
    <section className="order-card-ui" aria-label="Your cart">
      <Head icon="basket" title="Your cart" sub={count ? `${count} item${count > 1 ? 's' : ''}` : 'Empty'} />
      {count > 0 && (
        <>
          <Lines items={cart.items} />
          <dl className="ocu-totals">
            <div><dt>Subtotal</dt><dd>{inr(cart.items_subtotal)}</dd></div>
            <div><dt>Delivery fee</dt><dd>{inr(cart.delivery_fee)}</dd></div>
            {Number(cart.discount_amount) > 0 && <div><dt>Discount ({cart.coupon_code})</dt><dd>−{inr(cart.discount_amount)}</dd></div>}
            <div className="ocu-grand"><dt>Total</dt><dd>{inr(cart.grand_total)}</dd></div>
          </dl>
          {onViewCart && <button className="btn-ghost btn-block" onClick={onViewCart}>Open cart</button>}
        </>
      )}
    </section>
  )
}

export function OrderHistoryCard({ orders, onViewOrders }) {
  return (
    <section className="order-card-ui" aria-label="Your past orders">
      <Head icon="receipt" title="Your orders" sub="Newest first" />
      <ul className="ocu-lines">
        {orders.map((o) => (
          <li key={o.id}>
            <span className="ocu-name">
              {o.items.map((i) => `${i.quantity}× ${i.name}`).join(', ')}
              <small>
                #{o.id.slice(0, 8)} · {STATUS_LABEL[o.status] || o.status}
                {o.created_at && ` · ${new Date(o.created_at).toLocaleDateString([], { day: 'numeric', month: 'short' })}`}
              </small>
            </span>
            <span>{inr(o.total_amount)}</span>
          </li>
        ))}
      </ul>
      {onViewOrders && <button className="btn-ghost btn-block" onClick={onViewOrders}>View in My Orders</button>}
    </section>
  )
}

// The buttons are shortcuts: typing or saying the answer does the same.
export function CancelCard({ order, onAnswer, busy }) {
  return (
    <section className="order-card-ui" aria-label="Confirm cancellation">
      <Head icon="x" title="Cancel this order?" sub={`#${order.id.slice(0, 8)} · ${STATUS_LABEL[order.status] || order.status}`} />
      <Lines items={order.items} />
      <dl className="ocu-totals">
        <div className="ocu-grand"><dt>Total</dt><dd>{inr(order.total_amount)}</dd></div>
      </dl>
      {onAnswer && (
        <div className="ocu-actions">
          <button className="btn-primary" disabled={busy} onClick={() => onAnswer('Yes, cancel it.')}>Yes, cancel order</button>
          <button className="btn-ghost" disabled={busy} onClick={() => onAnswer('No.')}>Keep order</button>
        </div>
      )}
    </section>
  )
}
