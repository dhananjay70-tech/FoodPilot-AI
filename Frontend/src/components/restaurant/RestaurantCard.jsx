import FavoriteButton from '../ui/FavoriteButton'
import { ADDRESS_UNAVAILABLE } from '../../lib/format'

// Restaurant card for the Explore view — real API data only.
// No invented images: a monogram placeholder stands in for imagery.
export default function RestaurantCard({ restaurant, onViewMenu }) {
  const r = restaurant
  const priceLabel = r.price_band ? '₹'.repeat(Math.min(Math.max(r.price_band, 1), 4)) : null
  return (
    <article className="rest-card">
      <div className="rest-card-top">
        <div className="rest-thumb" aria-hidden>{(r.name || '?').slice(0, 1)}</div>
        <div className="rest-card-info">
          <h3 className="rest-name">{r.name}</h3>
          <div className="rest-meta">
            <span>{r.cuisine}</span>
            <span>·</span>
            <span>{r.city}</span>
            <span>·</span>
            <span>{ADDRESS_UNAVAILABLE}</span>
            {r.rating != null && <><span>·</span><span className="rating">★ {Number(r.rating).toFixed(1)}</span></>}
          </div>
        </div>
        <div className={`open-badge ${r.is_open ? 'open' : 'closed'}`}>
          {r.is_open ? 'Open' : 'Closed'}
        </div>
        <FavoriteButton kind="restaurants" id={r.id} name={r.name} />
      </div>
      <div className="rest-card-foot">
        {priceLabel && <span className="price-band">{priceLabel}</span>}
        {r.dish_count != null && <span className="muted">{r.dish_count} dishes</span>}
        {r.open_hours && <span className="muted">{r.open_hours}</span>}
        <button className="btn-ghost btn-small" onClick={() => onViewMenu(r)}>
          View menu
        </button>
      </div>
    </article>
  )
}
