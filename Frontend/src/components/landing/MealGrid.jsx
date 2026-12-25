import Icon from '../ui/Icon'
import { DISHES } from '../../data/mockMenu'

const inr = (v) => `₹${v}`

const FILTERS = [
  { id: 'all', label: 'All' },
  { id: 'veg', label: 'Pure Veg' },
  { id: 'rating4', label: 'Rating 4.0+' },
  { id: 'fast', label: 'Under 30 mins' },
  { id: 'offers', label: 'Offers' },
  { id: 'ai', label: 'AI Top Match', ai: true },
]

export function filterDishes({ category, filter, search }) {
  const q = (search || '').toLowerCase().trim()
  return DISHES.filter((d) => {
    if (category !== 'all' && d.category !== category) return false
    if (filter === 'veg' && d.vegType === 'nonveg') return false
    if (filter === 'rating4' && d.rating < 4.0) return false
    if (filter === 'fast' && d.time > 30) return false
    if (filter === 'offers' && !d.discount) return false
    if (filter === 'ai' && d.aiMatch < 94) return false
    if (q) {
      const terms = q.split(/\s+/).filter(Boolean)
      const hay = `${d.name} ${d.restaurant} ${d.category} ${d.cuisines} ${d.vegType}`.toLowerCase()
      if (!terms.some((t) => hay.includes(t))) return false
    }
    return true
  })
}

// One meal card — image, AI match pill, veg dot, rating, price, ADD stepper.
function MealCard({ dish, qty, onAdd, onQty }) {
  return (
    <article className="lp-meal">
      <div className="lp-meal-img">
        <img src={dish.img} alt={dish.name} loading="lazy" />
        <div className="lp-meal-img-fade" />
        <span className="lp-ai-pill"><Icon name="sparkles" size={11} /> {dish.aiMatch}% Match</span>
        {dish.discount && <span className="lp-meal-discount">{dish.discount}</span>}
      </div>
      <div className="lp-meal-body">
        <div className="lp-meal-title">
          <span className={`lp-veg-dot ${dish.vegType === 'veg' ? 'veg' : 'nonveg'}`} aria-label={dish.vegType === 'veg' ? 'Vegetarian' : 'Non-vegetarian'} />
          <h3>{dish.name}</h3>
          <span className="lp-rating">{dish.rating} <Icon name="star" size={11} /></span>
        </div>
        <p className="lp-meal-restaurant">{dish.restaurant}</p>
        <p className="lp-meal-meta">{dish.cuisines} • {dish.time}–{dish.time + 6} mins</p>
        <div className="lp-meal-foot">
          <div>
            <span className="lp-meal-price">{inr(dish.price)}</span>
            <span className="lp-meal-for2">{inr(dish.costForTwo)} for two</span>
          </div>
          {qty === 0 ? (
            <button className="lp-add-btn" onClick={() => onAdd(dish.id)}>ADD +</button>
          ) : (
            <div className="lp-stepper">
              <button onClick={() => onQty(dish.id, -1)} aria-label="Decrease quantity">−</button>
              <span>{qty}</span>
              <button onClick={() => onQty(dish.id, 1)} aria-label="Increase quantity">+</button>
            </div>
          )}
        </div>
      </div>
    </article>
  )
}

// Top Picks grid — category + pill filters + search, synced with cart qty.
export default function MealGrid({
  category, onCategory, filter, onFilter, search, cart, onAdd, onQty, onReset,
}) {
  const list = filterDishes({ category, filter, search })

  return (
    <section id="lp-menu" className="lp-section lp-grid-section">
      <div className="lp-grid-head">
        <div>
          <h2>Top Picks Near <span>{' '}You</span></h2>
          <p>Showing {list.length} restaurant{list.length === 1 ? '' : 's'} &amp; signature meals</p>
        </div>
        <div className="lp-filters">
          {FILTERS.map((f) => (
            <button
              key={f.id}
              className={`lp-filter ${filter === f.id ? 'active' : ''} ${f.ai ? 'ai' : ''}`}
              onClick={() => onFilter(f.id)}
            >
              {f.ai && <Icon name="sparkles" size={12} />} {f.label}
            </button>
          ))}
        </div>
      </div>

      {list.length === 0 ? (
        <div className="lp-empty">
          <div className="lp-empty-icon"><Icon name="utensilsCrossed" size={30} /></div>
          <h3>No matching dishes found</h3>
          <p>Try clearing your search or switching filters.</p>
          <button className="lp-hero-form-btn" onClick={onReset}>Reset All Filters</button>
        </div>
      ) : (
        <div className="lp-meal-grid">
          {list.map((d) => (
            <MealCard key={d.id} dish={d} qty={cart[d.id] || 0} onAdd={onAdd} onQty={onQty} />
          ))}
        </div>
      )}
    </section>
  )
}
