import { useState } from 'react'
import { addCartItem } from '../../services/cartService'
import { useCart } from '../../context/CartContext'
import DishImage from '../ui/DishImage'
import Icon from '../ui/Icon'
import { cuisineOfDish } from '../../lib/dishImages'
import FavoriteButton from '../ui/FavoriteButton'

const inr = (v) => `₹${Number(v ?? 0).toFixed(2).replace(/\.00$/, '')}`

const VEG_LABEL = { veg: 'Veg', egg: 'Egg', nonveg: 'Non-veg' }

// Dish card — used in menus and dish search. Prices come from the API;
// "Add" hits the real cart endpoint and refreshes shared cart state.
// `photo` turns the compact row into a tile with a picture of the dish.
export default function DishCard({ dish, restaurantName, onAdded, unavailable = false, photo = false }) {
  const { refresh } = useCart()
  const [busy, setBusy] = useState(false)
  const [added, setAdded] = useState(false)
  const [error, setError] = useState('')

  async function add() {
    setBusy(true); setError(''); setAdded(false)
    try {
      await addCartItem(dish.id, 1)
      await refresh()
      setAdded(true)
      onAdded?.()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className={`dish-card ${photo ? 'dish-tile' : ''}`}>
      {photo && (
        <div className="dish-photo">
          <DishImage name={dish.name} cuisine={cuisineOfDish(dish.name)} sizes="(max-width: 640px) 92vw, 300px" />
        </div>
      )}
      <div className="dish-card-main">
        <div className="dish-name">
          {dish.name}
          <span className={`veg-badge veg-${dish.veg_type}`}>{VEG_LABEL[dish.veg_type] || dish.veg_type}</span>
          {dish.jain_friendly && <span className="jain-badge">Jain</span>}
        </div>
        <div className="dish-meta">
          {(restaurantName || dish.restaurant_name) && <span>{restaurantName || dish.restaurant_name}</span>}
          {dish.spice_level > 0 && (
            <span className="spice" title={`Spice level ${dish.spice_level}`} aria-label={`Spice level ${dish.spice_level}`}>
              {Array.from({ length: Math.min(dish.spice_level, 5) }, (_, i) => <i key={i} />)}
            </span>
          )}
          {dish.prep_minutes != null && <span className="muted">{dish.prep_minutes} min</span>}
          {dish.rating != null && <span className="rating">★ {Number(dish.rating).toFixed(1)}</span>}
        </div>
        {dish.allergens?.length > 0 && (
          <div className="allergen-tag">Contains: {dish.allergens.join(', ')}</div>
        )}
        {photo && dish.restaurant_is_open === true && <div className="available-tag">Available now</div>}
        {dish.restaurant_is_open === false && <div className="closed-tag">Restaurant currently closed</div>}
        {error && <div className="panel-error">{error}</div>}
      </div>
      <div className="dish-card-side">
        <FavoriteButton kind="dishes" id={dish.id} name={dish.name} />
        <div className="dish-price">{inr(dish.price)}</div>
        <button className="btn-primary btn-small" onClick={add} disabled={busy || unavailable || dish.restaurant_is_open === false}>
          {busy ? '…' : added ? <><Icon name="check" size={13} strokeWidth={2.6} /> Added</> : 'Add'}
        </button>
      </div>
    </div>
  )
}
