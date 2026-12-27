import { useState } from 'react'
import { addCartItem } from '../../services/cartService'
import { useCart } from '../../context/CartContext'
import Icon from '../ui/Icon'
import { ADDRESS_UNAVAILABLE, inr } from '../../lib/format'

const VEG_LABEL = { veg: 'Veg', egg: 'Egg', nonveg: 'Non-veg' }
const BAND_LABEL = { 1: '₹', 2: '₹₹', 3: '₹₹₹' }

// the backend has no food photos, so a monogram stands in (never a stock image)
const initial = (name) => (String(name).trim()[0] || '?').toUpperCase()

// Structured recommendation cards built from the agent's `results`
// payload (real MCP tool data — restaurant/dish source_ids, prices,
// ratings, diet tags, ETA). "Add" uses the same authenticated cart API
// as the rest of the app and refreshes shared cart state.
export default function ResultCards({ results }) {
  const { refresh } = useCart()
  const [busyId, setBusyId] = useState(null)
  const [addedIds, setAddedIds] = useState(() => new Set())
  const [errors, setErrors] = useState({})

  const restaurants = results?.restaurants || []
  if (restaurants.length === 0) return null

  async function add(dish) {
    setBusyId(dish.dish_id)
    setErrors((e) => ({ ...e, [dish.dish_id]: '' }))
    try {
      await addCartItem(dish.dish_id, 1)
      await refresh()
      setAddedIds((s) => new Set(s).add(dish.dish_id))
    } catch (err) {
      setErrors((e) => ({ ...e, [dish.dish_id]: err.message }))
    } finally {
      setBusyId(null)
    }
  }

  return (
    <div className="result-cards">
      {restaurants.map((r) => (
        <article key={r.restaurant_id} className="result-card">
          <header className="result-card-head">
            <span className="result-tile" aria-hidden>{initial(r.name)}</span>
            <div className="result-card-title">
              <strong>{r.name}</strong>
              <span className="muted">{[r.cuisine, r.city, ADDRESS_UNAVAILABLE].filter(Boolean).join(' · ')}</span>
              <div className="result-card-meta">
                {r.rating != null && <span className="rating"><Icon name="star" size={12} /> {Number(r.rating).toFixed(1)}</span>}
                {r.price_band != null && <span>{BAND_LABEL[r.price_band] || r.price_band}</span>}
                {r.eta_minutes != null && <span title="Estimate: preparation time plus straight-line travel"><Icon name="clock" size={12} /> est. {r.eta_minutes} min</span>}
              </div>
            </div>
            <span className={`open-tag ${r.is_open ? 'is-open' : 'is-closed'}`}>{r.is_open ? 'Open' : 'Closed'}</span>
          </header>

          {r.dishes.length > 0 && (
            <ul className="result-dish-list">
              {r.dishes.map((d) => {
                const blocked = d.eligible === false || !r.is_open
                const reason = !r.is_open
                  ? 'Restaurant is closed'
                  : (d.ineligible_reason || 'Not eligible for your diet/allergens')
                const added = addedIds.has(d.dish_id)
                return (
                  <li key={d.dish_id} className={`result-dish ${blocked ? 'is-blocked' : ''}`}>
                    <div className="result-dish-info">
                      <span className="result-dish-name">{d.name}</span>
                      <span className="result-dish-tags">
                        {d.veg_type && <span className={`veg-badge veg-${d.veg_type}`}>{VEG_LABEL[d.veg_type] || d.veg_type}</span>}
                        {d.jain_friendly && <span className="jain-badge">Jain</span>}
                        {d.spice_level > 0 && (
                          <span className="spice" title={`Spice level ${d.spice_level}`}>
                            {Array.from({ length: Math.min(d.spice_level, 5) }, (_, i) => <i key={i} />)}
                          </span>
                        )}
                        {d.rating != null && <span className="rating"><Icon name="star" size={11} /> {Number(d.rating).toFixed(1)}</span>}
                      </span>
                      {d.allergens?.length > 0 && <span className="result-dish-sub muted">Contains: {d.allergens.join(', ')}</span>}
                      {blocked && <span className="result-dish-reason muted">{reason}</span>}
                      {errors[d.dish_id] && <span className="result-dish-error" role="alert">{errors[d.dish_id]}</span>}
                    </div>
                    <div className="result-dish-buy">
                      <strong>{inr(d.price)}</strong>
                      <button
                        className={`dish-add ${added ? 'is-added' : ''}`}
                        disabled={busyId === d.dish_id || blocked}
                        onClick={() => add(d)}
                        aria-label={`Add ${d.name} to cart`}
                        title={blocked ? reason : `Add ${d.name} to cart`}
                      >
                        {busyId === d.dish_id ? 'Adding…' : added
                          ? <><Icon name="check" size={13} strokeWidth={2.6} /> Added</>
                          : <><Icon name="plus" size={13} strokeWidth={2.6} /> Add</>}
                      </button>
                    </div>
                  </li>
                )
              })}
            </ul>
          )}
        </article>
      ))}
    </div>
  )
}
