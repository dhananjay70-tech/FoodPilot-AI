import { useState } from 'react'

// `action` is what the phone button does; features without one aren't built yet.
const FEATURES = [
  { title: 'AI Order Agent', icon: '🤖', text: 'Tell the AI your craving, budget and spice level. It finds dishes and builds your order.', action: 'agent', button: 'Try AI Agent' },
  { title: 'Healthy', icon: '🥗', text: 'Ask the AI for lighter meals such as salads, sprouts and idli.', action: 'healthy', button: 'Ask for healthy food' },
  { title: 'Veg Mode', icon: '🟢', text: 'Show only vegetarian dishes in the menu explorer.', action: 'veg', button: 'Show veg dishes' },
  { title: 'Plan a Party', icon: '🎉', text: 'Bulk platters and snacks for birthdays and office events.' },
  { title: 'Gourmet', icon: '🍝', text: 'Fine dining and chef-crafted dishes at home.' },
  { title: 'Offers', icon: '🏷️', text: 'See the coupons available to your account.', action: 'offers', button: 'Sign in to view' },
  { title: 'Food on Train', icon: '🚆', text: 'Restaurant meals delivered to your train seat.' },
  { title: 'Schedule Order', icon: '📅', text: 'Pick a date and time for your delivery.' },
]

export default function AppFeatures({ onAction }) {
  const [active, setActive] = useState(FEATURES[0])
  const column = (items) => (
    <div className="lx-features">
      {items.map((f) => (
        <button key={f.title} type="button" aria-pressed={active === f} onClick={() => setActive(f)}>
          <span aria-hidden="true">{f.icon}</span>
          {f.title}
          {!f.action && <small>Soon</small>}
        </button>
      ))}
    </div>
  )

  return (
    <section id="lp-features" className="lx-band lx-blush" aria-labelledby="lx-feat-title">
      <div className="lx-wrap lx-center lx-reveal">
        <h2 id="lx-feat-title" className="lx-big">What’s waiting for you<br />on the app?</h2>
        <p>Tap a feature card to preview it on the phone.</p>
        <div className="lx-features-grid">
          {column(FEATURES.slice(0, 4))}
          <div className="lx-phone">
            <i />
            <div className="lx-phone-card" key={active.title} aria-live="polite">
              <span aria-hidden="true">{active.icon}</span>
              <h3>{active.title}</h3>
              <p>{active.text}</p>
              {active.action
                ? <button type="button" className="lx-btn lx-btn-primary" onClick={() => onAction(active.action)}>{active.button} →</button>
                : <strong>Coming soon</strong>}
            </div>
          </div>
          {column(FEATURES.slice(4))}
        </div>
      </div>
    </section>
  )
}
