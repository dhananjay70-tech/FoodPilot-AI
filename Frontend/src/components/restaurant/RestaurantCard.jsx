import DishImage from '../ui/DishImage'
import FavoriteButton from '../ui/FavoriteButton'
import Icon from '../ui/Icon'
import { restaurantCover } from '../../lib/dishImages'
import { ADDRESS_UNAVAILABLE } from '../../lib/format'

// Restaurant card for Explore and Favorites — real API data only. The cover
// illustrates the cuisine; it is not a photo of this restaurant's food.
export default function RestaurantCard({ restaurant, onViewMenu }) {
  const r = restaurant
  const priceLabel = r.price_band ? '₹'.repeat(Math.min(Math.max(r.price_band, 1), 4)) : null
  return (
    <article className="rest-card">
      <div className="rest-cover">
        <DishImage
          {...restaurantCover(r)}
          cuisine={r.cuisine}
          sizes="(max-width: 640px) 92vw, 360px"
          alt={`${r.cuisine} food (illustrative photo)`}
        />
        <span className={`open-badge ${r.is_open ? 'open' : 'closed'}`}>
          {r.is_open ? 'Open' : 'Closed'}
        </span>
        <FavoriteButton kind="restaurants" id={r.id} name={r.name} />
      </div>
      <div className="rest-card-info">
        <div className="rest-title">
          <h3 className="rest-name">{r.name}</h3>
          {r.rating != null && (
            <span className="rest-rating" aria-label={`Rated ${Number(r.rating).toFixed(1)}`}>
              <Icon name="star" size={11} /> {Number(r.rating).toFixed(1)}
            </span>
          )}
        </div>
        <div className="rest-meta">
          <span>{r.cuisine}</span>
          <span>·</span>
          <span>{r.city}</span>
          <span>·</span>
          <span>{ADDRESS_UNAVAILABLE}</span>
        </div>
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
