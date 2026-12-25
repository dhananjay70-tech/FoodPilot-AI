import Icon from '../ui/Icon'

const NAV = [
  { id: 'dashboard', label: 'Dashboard', icon: 'grid' },
  { id: 'agent', label: 'AI Agent', icon: 'spark' },
  { id: 'restaurants', label: 'Restaurants', icon: 'store' },
  { id: 'explore', label: 'Explore Food', icon: 'utensils' },
  { id: 'cart', label: 'My Cart', icon: 'basket' },
  { id: 'orders', label: 'My Orders', icon: 'box' },
  { id: 'profile', label: 'Profile', icon: 'user' },
  { id: 'settings', label: 'Settings', icon: 'settings' },
]

// pf5 left sidebar — light premium nav. Active item gets a soft orange
// pill + orange icon. User card pinned to the bottom.
export default function AppSidebar({ view, onNavigate, user, onLogout, cartCount, open, onClose }) {
  const profile = user?.profile || {}
  const displayName = profile.full_name || user?.email?.split('@')[0] || 'You'
  const initial = (displayName[0] || 'U').toUpperCase()

  return (
    <>
      {open && <div className="side-backdrop" onClick={onClose} aria-hidden />}
      <aside className={`app-sidebar ${open ? 'open' : ''}`}>
        <button className="side-brand" onClick={() => { onNavigate('dashboard'); onClose?.() }}>
          <span className="side-brand-mark"><Icon name="bowl" size={20} strokeWidth={1.9} /></span>
          <span className="side-brand-text">
            <span className="side-brand-name">FoodPilot <em>AI</em></span>
            <span className="side-brand-sub">Premium food, delivered</span>
          </span>
        </button>

        <nav className="side-nav" aria-label="Main">
          {NAV.map((item) => (
            <button
              key={item.id}
              className={`side-link ${view === item.id ? 'active' : ''}`}
              onClick={() => { onNavigate(item.id); onClose?.() }}
              aria-current={view === item.id ? 'page' : undefined}
            >
              <Icon name={item.icon} size={17} strokeWidth={1.9} />
              <span>{item.label}</span>
              {item.id === 'cart' && cartCount > 0 && <span className="side-badge">{cartCount}</span>}
            </button>
          ))}
          <div className="side-divider" />
          <button
            className={`side-link side-link-demo ${view === 'superapp' ? 'active' : ''}`}
            onClick={() => { onNavigate('superapp'); onClose?.() }}
            title="Standalone super-app prototype (demo data)"
          >
            <Icon name="compass" size={17} strokeWidth={1.9} />
            <span>Super App <em className="side-demo-tag">demo</em></span>
          </button>
        </nav>

        <div className="side-user">
          <span className="side-avatar" aria-hidden>{initial}</span>
          <span className="side-user-meta">
            <strong>{displayName}</strong>
            <em>{user?.email || ''}</em>
          </span>
          <button className="side-icon-btn" onClick={onLogout} title="Logout" aria-label="Logout">
            <Icon name="logout" size={16} strokeWidth={1.9} />
          </button>
        </div>
      </aside>
    </>
  )
}
