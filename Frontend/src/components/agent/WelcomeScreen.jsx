import Icon from '../ui/Icon'
import { useAuth } from '../../context/AuthContext'

export const QUICK_ACTIONS = [
  { icon: 'mapPin', title: 'Restaurants near me', hint: 'Open places around you', prompt: 'Find restaurants near me.' },
  { icon: 'sparkles', title: 'Dinner ideas', hint: 'A recommendation for tonight', prompt: 'Recommend something for dinner.' },
  { icon: 'heart', title: 'Vegetarian food', hint: 'Veg dishes you can order', prompt: 'Find vegetarian food.' },
  { icon: 'badgePercent', title: 'Under ₹200', hint: 'Easy on the wallet', prompt: 'Suggest food under ₹200.' },
  { icon: 'bike', title: 'Track my order', hint: 'Check your latest order', prompt: 'Track my order.' },
]

function greeting(hour) {
  if (hour < 12) return 'Good morning'
  return hour < 17 ? 'Good afternoon' : 'Good evening'
}

export default function WelcomeScreen({ onPick }) {
  const { user } = useAuth()
  const firstName = user?.profile?.full_name?.trim().split(/\s+/)[0]
  return (
    <div className="welcome">
      <h2>{greeting(new Date().getHours())}{firstName ? `, ${firstName}` : ''}.<br />What are you <b>craving</b>?</h2>
      <p className="muted">
        Type or talk in English, हिन्दी or Hinglish. I’ll find food that fits your diet,
        fill your cart and ask before ordering anything.
      </p>
      <div className="quick-grid">
        {QUICK_ACTIONS.map((a) => (
          <button key={a.title} className="quick-card" onClick={() => onPick(a.prompt)}>
            <span className="quick-icon"><Icon name={a.icon} size={17} /></span>
            <span className="quick-text">
              <strong>{a.title}</strong>
              <span>{a.hint}</span>
            </span>
          </button>
        ))}
      </div>
    </div>
  )
}
