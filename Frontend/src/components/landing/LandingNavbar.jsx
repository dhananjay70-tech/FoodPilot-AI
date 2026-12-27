import { useEffect, useState } from 'react'
import Icon from '../ui/Icon'

const LINKS = [
  { href: '#lp-menu', label: 'Explore Dishes' },
  { href: '#lp-restaurants', label: 'Restaurants' },
  { href: '#lp-ai', label: 'How AI Works' },
  { href: '#lp-features', label: 'App Features' },
  { href: '#lp-offers', label: 'Gold', icon: 'crown' },
]

// Floating glass bar over the hero.
export default function LandingNavbar({ onSignIn, onAgent }) {
  const [scrolled, setScrolled] = useState(false)
  const [open, setOpen] = useState(false)

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 24)
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  useEffect(() => {
    if (!open) return undefined
    const onKey = (e) => { if (e.key === 'Escape') setOpen(false) }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open])

  return (
    <header className={`lx-nav ${scrolled ? 'scrolled' : ''}`}>
      <div className="lx-nav-inner">
        <a className="lx-logo" href="#lp-top" aria-label="FoodPilot AI home">
          Food Pilot <span>AI v2</span>
        </a>

        <nav id="lx-nav-menu" className={`lx-nav-menu ${open ? 'open' : ''}`} aria-label="Main">
          {LINKS.map((l) => (
            <a key={l.href} href={l.href} onClick={() => setOpen(false)}>
              {l.icon && <Icon name={l.icon} size={14} />} {l.label}
            </a>
          ))}
          <button type="button" onClick={onSignIn}>Sign In</button>
        </nav>

        <div className="lx-nav-actions">
          <button type="button" className="lx-btn lx-btn-glass lx-nav-ai" onClick={() => onAgent?.('')}>
            <Icon name="sparkles" size={14} /> Ask AI
          </button>
          <button type="button" className="lx-btn lx-btn-primary lx-nav-cart" onClick={onSignIn} aria-label="Cart (sign in to view)">
            <Icon name="basket" size={16} /> <span>Cart</span>
          </button>
          <button
            type="button"
            className="lx-nav-toggle"
            onClick={() => setOpen((v) => !v)}
            aria-expanded={open}
            aria-controls="lx-nav-menu"
            aria-label={open ? 'Close menu' : 'Open menu'}
          >
            <Icon name={open ? 'x' : 'menu'} size={20} />
          </button>
        </div>
      </div>
    </header>
  )
}
