import { useState } from 'react'
import Icon from '../ui/Icon'
import { HERO_IMAGE } from '../../data/mockMenu'

const CHIPS = [
  { emoji: '🌶️', label: 'Spicy dinner under ₹250', query: 'spicy dinner' },
  { emoji: '💪', label: 'High-protein gym lunch', query: 'protein bowl' },
  { emoji: '🧀', label: 'Late night cheesy snacks', query: 'pizza burger' },
  { emoji: '🍰', label: 'Sweet craving', query: 'dessert' },
]

// Hero banner — appetite-first layout with integrated AI craving prompt.
export default function Hero({ location, onSearch }) {
  const [value, setValue] = useState('')

  function submit(e) {
    e.preventDefault()
    const q = value.trim()
    if (!q) return
    onSearch(q)
  }

  function chip(q) {
    onSearch(q)
  }

  return (
    <section className="lp-hero">
      <img className="lp-hero-bg" src={HERO_IMAGE} alt="Delicious food spread" />
      <div className="lp-hero-overlay" />
      <div className="lp-hero-content">
        <div className="lp-hero-badge">
          <span className="lp-live-dot" />
          Delivering lightning-fast to <strong>{location}</strong>
        </div>
        <h1>
          Craving something great?<br />
          Let <span className="lp-gradient-text">Food Pilot AI</span> order it.
        </h1>
        <p>
          Discover the best biryani, bowls, pizzas &amp; thalis near you—or tell our AI
          your mood and budget for an instant personalized match.
        </p>

        <form className="lp-hero-form" onSubmit={submit}>
          <div className="lp-hero-form-field">
            <Icon name="sparkles" size={18} className="lp-hero-form-icon" />
            <input
              type="text"
              placeholder='Try: "Spicy dinner under ₹250" or "High-protein gym lunch"'
              value={value}
              onChange={(e) => setValue(e.target.value)}
              aria-label="Describe what you're craving"
            />
          </div>
          <button type="submit" className="lp-hero-form-btn">
            <Icon name="wand" size={15} /> Find with AI
          </button>
        </form>

        <div className="lp-hero-chips">
          {CHIPS.map((c) => (
            <button key={c.query} type="button" className="lp-hero-chip" onClick={() => chip(c.query)}>
              {c.emoji} {c.label}
            </button>
          ))}
        </div>
      </div>
    </section>
  )
}
