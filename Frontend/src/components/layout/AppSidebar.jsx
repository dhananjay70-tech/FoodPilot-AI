import { useEffect, useState } from 'react'
import {
  BadgePercent, Bike, CircleHelp, Heart, LayoutDashboard, LogOut, MapPin, Package,
  Settings, ShoppingBag, Sparkles, Store, User, Utensils, X,
} from 'lucide-react'
import Icon from '../ui/Icon'
import { listOrders } from '../../services/orderService'
import { STATUS_LABELS, isActiveOrder } from '../../lib/orders'

// `soon` marks a feature with no backend behind it: the item stays visible but
// opens nothing. Remove the flag only once the page and its API both work.
const GROUPS = [
  {
    title: 'Main menu',
    items: [
      { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
      { id: 'agent', label: 'AI Agent', icon: Sparkles },
      { id: 'restaurants', label: 'Restaurants', icon: Store },
      { id: 'explore', label: 'Explore Food', icon: Utensils },
      { id: 'favorites', label: 'Favorites', icon: Heart },
      { id: 'cart', label: 'My Cart', icon: ShoppingBag },
      { id: 'orders', label: 'My Orders', icon: Package },
      { id: 'tracking', label: 'Live Order Tracking', icon: Bike },
    ],
  },
  {
    title: 'Account',
    items: [
      { id: 'profile', label: 'Profile', icon: User },
      { id: 'addresses', label: 'Saved Addresses', icon: MapPin },
      { id: 'offers', label: 'Offers & Rewards', icon: BadgePercent },
      { id: 'settings', label: 'Settings', icon: Settings },
      { id: 'help', label: 'Help & Support', icon: CircleHelp },
    ],
  },
]

// Pages reached from inside another page keep their parent highlighted.
const PARENT = { menu: 'restaurants', checkout: 'cart', dietary: 'profile' }

const POLL_MS = 30000
const NOTICE_MS = 3000

// Orders still on their way, newest first. Re-read on navigation and while the tab is visible.
function useActiveOrders(view) {
  const [active, setActive] = useState([])
  useEffect(() => {
    let cancelled = false
    const load = () =>
      listOrders({ limit: 50 })
        .then((data) => { if (!cancelled) setActive((data.items || []).filter(isActiveOrder)) })
        .catch(() => { if (!cancelled) setActive([]) }) // no badge rather than a stale one
    load()
    const timer = setInterval(() => { if (!document.hidden) load() }, POLL_MS)
    return () => { cancelled = true; clearInterval(timer) }
  }, [view])
  return active
}

export default function AppSidebar({ view, onNavigate, user, onLogout, cartCount, open, onClose }) {
  const profile = user?.profile || {}
  const displayName = profile.full_name || user?.email?.split('@')[0] || 'You'
  const initial = (displayName[0] || 'U').toUpperCase()
  const activeOrders = useActiveOrders(view)
  const current = PARENT[view] || view
  const [notice, setNotice] = useState('')

  useEffect(() => {
    if (!notice) return
    const timer = setTimeout(() => setNotice(''), NOTICE_MS)
    return () => clearTimeout(timer)
  }, [notice])

  useEffect(() => {
    if (!open) return
    const onKey = (e) => { if (e.key === 'Escape') onClose?.() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, onClose])

  function go(id) {
    setNotice('')
    onNavigate(id)
    onClose?.()
  }

  function select(item) {
    if (item.soon) setNotice(`${item.label}: this feature is coming soon.`)
    else go(item.id)
  }

  function badge(item) {
    if (item.soon) return <span className="side-soon">Coming soon</span>
    if (item.id === 'cart' && cartCount > 0) {
      return <span className="side-badge" aria-label={`${cartCount} items in cart`}>{cartCount}</span>
    }
    if (item.id === 'tracking' && activeOrders.length > 0) {
      const text = activeOrders.length === 1
        ? STATUS_LABELS[activeOrders[0].status]
        : `${activeOrders.length} active`
      return <span className="side-status">{text}</span>
    }
    return null
  }

  return (
    <>
      {open && <div className="side-backdrop" onClick={onClose} aria-hidden />}
      <aside className={`app-sidebar ${open ? 'open' : ''}`}>
        <div className="side-head">
          <button className="side-brand" onClick={() => go('dashboard')}>
            <span className="side-brand-mark"><Icon name="bowl" size={20} strokeWidth={1.9} /></span>
            <span className="side-brand-text">
              <span className="side-brand-name">FoodPilot <em>AI</em></span>
              <span className="side-brand-sub">Premium food, delivered</span>
            </span>
          </button>
          <button className="side-close" onClick={onClose} aria-label="Close menu">
            <X size={18} />
          </button>
        </div>

        <nav className="side-nav" aria-label="Main">
          {GROUPS.map((group) => (
            <div key={group.title} className="side-group" role="group" aria-label={group.title}>
              <p className="side-group-title" aria-hidden>{group.title}</p>
              {group.items.map((item) => {
                const Glyph = item.icon
                const isCurrent = current === item.id
                return (
                  <button
                    key={item.id}
                    className={`side-link ${isCurrent ? 'active' : ''} ${item.soon ? 'is-soon' : ''}`}
                    onClick={() => select(item)}
                    aria-current={isCurrent ? 'page' : undefined}
                  >
                    <Glyph size={18} strokeWidth={1.75} aria-hidden />
                    <span className="side-link-label">{item.label}</span>
                    {badge(item)}
                  </button>
                )
              })}
            </div>
          ))}
        </nav>

        <div className="side-user">
          <span className="side-avatar" aria-hidden>{initial}</span>
          <span className="side-user-meta">
            <strong>{displayName}</strong>
            <em>{user?.email || ''}</em>
          </span>
          <button className="side-icon-btn" onClick={onLogout} title="Logout" aria-label="Logout">
            <LogOut size={16} strokeWidth={1.75} />
          </button>
        </div>
      </aside>
      {/* outside the drawer, whose transform would trap a fixed element */}
      <div className="side-toast-region" role="status">
        {notice && <span className="side-toast">{notice}</span>}
      </div>
    </>
  )
}
