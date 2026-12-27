import { useState } from 'react'
import DishImage from '../ui/DishImage'
import Icon from '../ui/Icon'
import { inr } from '../../lib/format'
import { useDishes } from './catalog'

const MOODS = {
  comfort: { label: 'Comfort & Spicy', keep: (d) => d.spice_level >= 3 },
  light: { label: 'Quick bite', keep: (d) => d.prep_minutes < 20 },
  any: { label: 'Anything good', keep: () => true },
}

// Pick a mood, budget and diet; shows the best rated dish on the menu that fits.
export default function AiComboSection({ onAdd }) {
  const [mood, setMood] = useState('comfort')
  const [budget, setBudget] = useState('500')
  const [diet, setDiet] = useState('any')
  const [picked, setPicked] = useState({ mood: 'comfort', budget: '500', diet: 'any' })
  const { data, error } = useDishes({
    maxPrice: picked.budget,
    vegType: picked.diet === 'veg' ? 'veg' : '',
  })
  const dish = data?.items.find((d) => d.restaurant_is_open !== false && MOODS[picked.mood].keep(d))

  return (
    <section id="lp-ai" className="lx-section" aria-labelledby="lx-pick-title">
      <div className="lx-pick">
        <div>
          <p className="lx-kicker">Can't decide?</p>
          <h2 id="lx-pick-title">Let the menu pick for you.</h2>
          <p>Choose a mood, budget and diet to see the highest rated dish that fits.</p>
          <div className="lx-pick-fields">
            <label>Mood
              <select value={mood} onChange={(e) => setMood(e.target.value)}>
                {Object.entries(MOODS).map(([id, m]) => <option key={id} value={id}>{m.label}</option>)}
              </select>
            </label>
            <label>Budget
              <select value={budget} onChange={(e) => setBudget(e.target.value)}>
                <option value="300">Under ₹300</option>
                <option value="500">Under ₹500</option>
                <option value="800">Under ₹800</option>
              </select>
            </label>
            <label>Diet
              <select value={diet} onChange={(e) => setDiet(e.target.value)}>
                <option value="any">Veg &amp; Non-Veg</option>
                <option value="veg">Pure Veg Only</option>
              </select>
            </label>
          </div>
          <button type="button" className="lx-btn lx-btn-primary" onClick={() => setPicked({ mood, budget, diet })}>
            <Icon name="wand" size={15} /> Show my dish
          </button>
        </div>

        <div className="lx-pick-result" aria-live="polite">
          {dish ? (
            <>
              <DishImage name={dish.name} sizes="(max-width: 700px) 85vw, 420px" />
              <div className="lx-card-title">
                <h3>{dish.name}</h3>
                <span className="lx-price">{inr(dish.price)}</span>
              </div>
              <p className="lx-meta">
                {dish.restaurant_name}{dish.rating != null && ` · ★ ${Number(dish.rating).toFixed(1)}`}
              </p>
              <button type="button" className="lx-btn lx-btn-light" onClick={() => onAdd(dish)}>
                <Icon name="basket" size={15} /> Add to cart
              </button>
            </>
          ) : (
            <p>{error || (data ? 'No dish on the menu matches those picks.' : 'Loading the menu…')}</p>
          )}
        </div>
      </div>
    </section>
  )
}
