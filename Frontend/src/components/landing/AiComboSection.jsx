import { useState } from 'react'
import Icon from '../ui/Icon'
import { DISHES } from '../../data/mockMenu'

const inr = (v) => `₹${v}`

function pickCombo(mood, diet) {
  if (diet === 'veg') {
    if (mood === 'fit') return DISHES[3]
    if (mood === 'party') return DISHES[1]
    return DISHES[2]
  }
  if (mood === 'fit') return DISHES[3]
  if (mood === 'party') return DISHES[1]
  return DISHES[0]
}

// AI Concierge — mood/budget/diet picker that "generates" a curated combo.
// (Demo matcher over the mock catalog; the real agent path takes over after sign-in.)
export default function AiComboSection({ onAddCombo }) {
  const [mood, setMood] = useState('comfort')
  const [budget, setBudget] = useState('500')
  const [diet, setDiet] = useState('any')
  const [combo, setCombo] = useState(() => pickCombo('comfort', 'any'))
  const [generated, setGenerated] = useState(false)

  function generate() {
    setCombo(pickCombo(mood, diet))
    setGenerated(true)
  }

  return (
    <section id="lp-ai" className="lp-section lp-ai">
      <div className="lp-ai-card">
        <div className="lp-ai-left">
          <span className="lp-ai-badge"><Icon name="sparkles" size={12} /> Food Pilot AI Concierge</span>
          <h2>Can't decide what to eat?<br /><span>Build an instant AI combo.</span></h2>
          <p>
            Pick your mood, budget, and diet—our AI matches the highest-rated main,
            side, and drink near you with savings baked in.
          </p>

          <div className="lp-ai-selects">
            <div>
              <label>Mood</label>
              <select value={mood} onChange={(e) => setMood(e.target.value)}>
                <option value="comfort">Comfort &amp; Spicy</option>
                <option value="fit">High-Protein Fit</option>
                <option value="party">Party / Cheesy</option>
              </select>
            </div>
            <div>
              <label>Budget</label>
              <select value={budget} onChange={(e) => setBudget(e.target.value)}>
                <option value="300">Under ₹300</option>
                <option value="500">Under ₹500</option>
                <option value="800">Under ₹800</option>
              </select>
            </div>
            <div>
              <label>Diet</label>
              <select value={diet} onChange={(e) => setDiet(e.target.value)}>
                <option value="any">Veg &amp; Non-Veg</option>
                <option value="veg">Pure Veg Only</option>
              </select>
            </div>
          </div>

          <button className="lp-ai-generate" onClick={generate}>
            <Icon name="wand" size={15} /> Generate My Meal Plan
          </button>
        </div>

        <div className="lp-ai-right">
          <div className="lp-combo" key={combo.id}>
            <div className="lp-combo-head">
              <div>
                <span className="lp-combo-tag">Curated AI Combo • {combo.aiMatch}% Fit</span>
                <h3>{combo.name}</h3>
                <p>+ Mint Cooler / Cold Drink Included</p>
              </div>
              <span className="lp-combo-price">{inr(combo.price)}</span>
            </div>
            <img src={combo.img} alt={combo.name} />
            <button
              className="lp-combo-add"
              onClick={() => onAddCombo(combo.id)}
            >
              <Icon name="basket" size={15} /> Add Combo to Cart • {inr(combo.price)}
            </button>
            {generated && <p className="lp-combo-note">Fresh combo generated for your picks.</p>}
          </div>
        </div>
      </div>
    </section>
  )
}
