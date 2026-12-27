import { useState } from 'react'
import DishImage from '../ui/DishImage'
import { inr } from '../../lib/format'
import { useDishes } from './catalog'

const STEPS = [
  ['Voice or Text Craving', 'Say “Spicy chicken biryani under ₹300, high rating.”'],
  ['Restaurant Comparison', 'Searches the menus by price, rating, diet and delivery time.'],
  ['Budget & Allergy Check', 'Keeps to your limit, fees included, and skips declared allergens.'],
  ['Confirm & Track', 'You approve the order, then follow its status.'],
]

const PRESETS = {
  veg: { pill: '🥗 Veg Salad', prompt: 'A vegetarian salad under ₹300', query: { q: 'salad', vegType: 'veg', maxPrice: '300' } },
  biryani: { pill: '🍛 Spicy Biryani', prompt: 'Chicken biryani under ₹300, top rated', query: { q: 'chicken biryani', maxPrice: '300' } },
  sweet: { pill: '🍮 Something Sweet', prompt: 'Gulab jamun under ₹200', query: { q: 'gulab jamun', maxPrice: '200' } },
}

// Dark showcase. The console runs its example against the real menu.
export default function AiShowcase({ onAgent }) {
  const [step, setStep] = useState(0)
  const [key, setKey] = useState('veg')
  const preset = PRESETS[key]
  const { data, error } = useDishes(preset.query)
  const dish = data?.items.find((d) => d.restaurant_is_open !== false)

  return (
    <section id="lp-ai" className="lx-band lx-ai" aria-labelledby="lx-ai-title">
      <div className="lx-wrap lx-ai-grid">
        <div className="lx-reveal">
          <p className="lx-tag"><span className="lx-dot" /> AI Ordering Engine</p>
          <h2 id="lx-ai-title">Stop scrolling.<br />Let your <em>AI Agent</em> order.</h2>
          <p className="lx-ai-sub">
            FoodPilot's AI reads the menus, delivery fees and your preferences, then builds the order for you to approve.
          </p>
          <ol className="lx-steps">
            {STEPS.map(([title, text], i) => (
              <li key={title}>
                <button type="button" aria-pressed={step === i} onClick={() => setStep(i)} onMouseEnter={() => setStep(i)}>
                  <b>{i + 1}</b>
                  <span><strong>{title}</strong>{text}</span>
                </button>
              </li>
            ))}
          </ol>
        </div>

        <div className="lx-console lx-reveal">
          <div className="lx-console-in">
            <div className="lx-console-bar"><i /><i /><i /><span>foodpilot-ai-engine</span><em><span className="lx-dot" /> Live menu</em></div>
            <div className="lx-console-pills">
              Try:
              {Object.entries(PRESETS).map(([id, p]) => (
                <button key={id} type="button" aria-pressed={key === id} onClick={() => setKey(id)}>{p.pill}</button>
              ))}
            </div>
            <p className={`lx-bubble ${step === 0 ? 'focus' : ''}`}>“{preset.prompt}”</p>
            <ul className={`lx-log ${step === 1 || step === 2 ? 'focus' : ''}`} aria-live="polite">
              <li className="lx-scan" key={key} aria-hidden="true" />
              <li>{error ? `Search failed: ${error}` : data ? '✓ Searched the menu' : 'Searching the menu…'}</li>
              {data && <li>✓ {data.total} dish{data.total === 1 ? '' : 'es'} within the request</li>}
              {dish && <li>✓ Highest rated at an open restaurant picked</li>}
            </ul>
            {dish ? (
              <div className={`lx-rec ${step === 3 ? 'focus' : ''}`}>
                <DishImage name={dish.name} sizes="80px" />
                {dish.rating != null && <b className="lx-rec-rating">{Number(dish.rating).toFixed(1)} ★</b>}
                <div>
                  <strong>{dish.name}</strong>
                  <span>{dish.restaurant_name}{dish.rating != null && ` · ★ ${Number(dish.rating).toFixed(1)}`}</span>
                  <span className="lx-price">{inr(dish.price)}</span>
                </div>
                <button type="button" className="lx-btn lx-btn-light" onClick={() => onAgent(preset.prompt)}>Launch AI Agent →</button>
              </div>
            ) : data && <p className="lx-meta">No open restaurant has a match right now.</p>}
          </div>
        </div>
      </div>
    </section>
  )
}
