import Icon from '../ui/Icon'

export default function CartItem({ item, busy, onQty, onRemove }) {
  const inr = (v) => `₹${Number(v ?? 0).toFixed(2).replace(/\.00$/, '')}`
  return (
    <li className={`cart-item ${item.restaurant_is_open === false ? 'cart-item-closed' : ''}`}>
      <div className="cart-item-main">
        <div className="cart-item-name">
          {item.dish_name}
          <span className={`veg-badge veg-${item.veg_type}`}>{item.veg_type === 'veg' ? 'Veg' : item.veg_type === 'egg' ? 'Egg' : 'Non-veg'}</span>
        </div>
        <div className="cart-item-meta">
          {item.restaurant_name}
          {item.allergens?.length > 0 && <span className="allergen-tag"><Icon name="alert" size={11} strokeWidth={2.2} />{item.allergens.join(', ')}</span>}
          {item.restaurant_is_open === false && <span className="closed-tag">restaurant closed</span>}
        </div>
        <div className="cart-item-price">{inr(item.unit_price)} each · {inr(item.line_total)}</div>
      </div>
      <div className="cart-item-qty">
        <button onClick={() => onQty(item.quantity - 1)} disabled={busy || item.quantity <= 1} aria-label="Decrease quantity"><Icon name="minus" size={11} strokeWidth={2.6} /></button>
        <span>{item.quantity}</span>
        <button onClick={() => onQty(item.quantity + 1)} disabled={busy || item.quantity >= 99} aria-label="Increase quantity"><Icon name="plus" size={11} strokeWidth={2.6} /></button>
        <button className="qty-remove" onClick={onRemove} disabled={busy} aria-label="Remove item"><Icon name="x" size={10} strokeWidth={2.4} /></button>
      </div>
    </li>
  )
}
