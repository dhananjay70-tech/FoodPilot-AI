import Icon from '../ui/Icon'

// Restaurant card — image, AI match pill, wishlist heart, veg dot,
// rating, aiTag, price + ADD/stepper. Click opens the menu modal.
export function RestaurantCard({ r, qty, wished, onAdd, onQty, onToggleWish, onOpenMenu }) {
  return (
    <article className="sa-rest" onClick={onOpenMenu}>
      <div className="sa-rest-img">
        <img src={r.img} alt={r.name} loading="lazy" />
        <div className="sa-rest-img-fade" />
        <span className="sa-ai-match"><Icon name="sparkles" size={11} className="sa-icon-orange" /> {r.aiMatch}% AI Match</span>
        <button
          className="sa-wish"
          onClick={(e) => { e.stopPropagation(); onToggleWish() }}
          aria-label={wished ? 'Remove from saved' : 'Save restaurant'}
        >
          <Icon name="heart" size={15} className={wished ? 'sa-heart-on' : ''} />
        </button>
        <span className="sa-rest-discount">{r.discount}</span>
      </div>
      <div className="sa-rest-body">
        <div className="sa-rest-title">
          <span className="sa-rest-name">
            <span className={`sa-veg-dot ${r.isVeg ? 'veg' : 'nonveg'}`} />
            <h3>{r.name}</h3>
          </span>
          <span className="sa-rating">{r.rating} ★</span>
        </div>
        <p className="sa-rest-meta">{r.category} • {r.time} mins • {r.dist}</p>
        <p className="sa-ai-tag">✨ {r.aiTag}</p>
        <div className="sa-rest-foot">
          <span className="sa-rest-price">₹{r.price} <small>avg</small></span>
          {qty === 0 ? (
            <button className="sa-add-btn" onClick={(e) => { e.stopPropagation(); onAdd() }}>ADD +</button>
          ) : (
            <div className="sa-stepper sa-stepper-green" onClick={(e) => e.stopPropagation()}>
              <button onClick={() => onQty(-1)} aria-label="Decrease">−</button>
              <span>{qty}</span>
              <button onClick={() => onQty(1)} aria-label="Increase">+</button>
            </div>
          )}
        </div>
      </div>
    </article>
  )
}

// Full menu modal for a restaurant.
export function MenuModal({ restaurant, onClose, onAdd }) {
  if (!restaurant) return null
  const r = restaurant
  return (
    <div className="sa-modal-backdrop" onClick={onClose}>
      <div className="sa-menu-modal" onClick={(e) => e.stopPropagation()}>
        <div className="sa-menu-head">
          <img src={r.img} alt={r.name} />
          <div className="sa-menu-head-fade" />
          <button className="sa-menu-close" onClick={onClose} aria-label="Close menu"><Icon name="x" size={16} /></button>
          <div className="sa-menu-head-text">
            <p>{r.aiMatch}% AI Match • {r.time} mins</p>
            <h3>{r.name}</h3>
          </div>
        </div>
        <div className="sa-menu-body">
          {r.menu.map((m) => (
            <div key={m.id} className="sa-menu-item">
              <div className="sa-menu-item-info">
                <p className="sa-menu-item-name">
                  <span className={`sa-veg-dot ${m.isVeg ? 'veg' : 'nonveg'}`} /> {m.name}
                </p>
                <p className="sa-menu-item-desc">{m.desc}</p>
                <p className="sa-menu-item-price">₹{m.price}</p>
              </div>
              <button className="sa-add-btn sa-add-solid" onClick={() => onAdd(m)}>ADD +</button>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
