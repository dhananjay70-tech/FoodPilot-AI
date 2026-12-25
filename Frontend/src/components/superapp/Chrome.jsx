import Icon from '../ui/Icon'
import { SA_LOCATIONS } from '../../data/mockSuperApp'

const TABS = [
  { id: 'home', label: 'Home Feed', short: 'Home', icon: 'home' },
  { id: 'orders', label: 'My Orders', short: 'Orders', icon: 'receipt' },
  { id: 'planner', label: 'AI Meal Planner', short: 'AI Plan', icon: 'sparkles', ai: true },
  { id: 'saved', label: 'Saved', short: 'Saved', icon: 'heart' },
  { id: 'insights', label: 'Insights', short: 'Insights', icon: 'pieChart' },
]

// Desktop left rail (pf5). pf5 tabs switch inside the super-app view.
export function SARail({ tab, onTab, wishlistCount, ordersCount }) {
  return (
    <aside className="sa-rail">
      <div>
        <div className="sa-rail-brand">
          <span className="sa-brand-mark"><Icon name="compass" size={20} strokeWidth={1.9} /></span>
          <span className="sa-brand-text">
            <span className="sa-brand-name">Food Pilot <em>AI</em></span>
            <span className="sa-brand-sub">Super-App</span>
          </span>
        </div>
        <nav className="sa-rail-nav">
          {TABS.map((t) => (
            <button
              key={t.id}
              className={`sa-rail-btn ${tab === t.id ? 'active' : ''}`}
              onClick={() => onTab(t.id)}
            >
              <Icon name={t.icon} size={16} className={t.ai ? 'sa-icon-orange' : ''} />
              <span>{t.label}</span>
              {t.id === 'orders' && ordersCount > 0 && (
                <span className="sa-live-chip">{ordersCount} Live</span>
              )}
              {t.id === 'saved' && (
                <span className="sa-count">{wishlistCount}</span>
              )}
            </button>
          ))}
        </nav>
      </div>
      <div className="sa-user-card">
        <div className="sa-user-row">
          <span className="sa-avatar">{/* initials */}YO</span>
          <span className="sa-user-meta">
            <strong>You</strong>
            <em><Icon name="crown" size={11} /> ONE Gold</em>
          </span>
        </div>
        <p>Free Delivery &amp; extra 15% AI coupon savings active.</p>
      </div>
    </aside>
  )
}

// Sticky top header: location, global search + instant dropdown, AI + cart.
export function SAHeader({ onExit, location, onLocation, search, onSearch, searchHits, onPickHit, cartCount, cartSubtotal, onAI, onCart }) {
  return (
    <header className="sa-header">
      <div className="sa-header-left">
        {onExit && (
          <button className="sa-icon-btn" onClick={onExit} aria-label="Back to FoodPilot dashboard" title="Back to dashboard">
            <Icon name="arrowLeft" size={16} />
          </button>
        )}
        <span className="sa-brand-mark sa-brand-mark-sm"><Icon name="compass" size={17} strokeWidth={1.9} /></span>
        <label className="sa-location">
          <Icon name="mapPin" size={15} />
          <select value={location} onChange={(e) => onLocation(e.target.value)} aria-label="Select location">
            {SA_LOCATIONS.map((l) => <option key={l}>{l}</option>)}
          </select>
          <span className="sa-location-sub">Delivering in 18–25 mins</span>
        </label>
      </div>

      <div className="sa-search">
        <Icon name="search" size={15} className="sa-search-icon" />
        <input
          type="text"
          placeholder="Search biryani, bowls, pizza, or restaurants..."
          value={search}
          onChange={(e) => onSearch(e.target.value)}
          autoComplete="off"
        />
        {search && (
          <button className="sa-search-clear" onClick={() => onSearch('')} aria-label="Clear search">
            <Icon name="x" size={13} />
          </button>
        )}
        {search && (
          <div className="sa-search-drop">
            {searchHits.length === 0 && <p className="sa-search-empty">No instant matches found</p>}
            {searchHits.map((r) => (
              <button key={r.id} className="sa-search-hit" onClick={() => onPickHit(r)}>
                <img src={r.img} alt="" />
                <span>
                  <strong>{r.name}</strong>
                  <small>{r.category} • ₹{r.price} avg</small>
                </span>
              </button>
            ))}
          </div>
        )}
      </div>

      <div className="sa-header-right">
        <button className="sa-ai-btn" onClick={onAI}>
          <Icon name="sparkles" size={13} /> <span className="sa-hide-sm">Food Pilot AI</span>
        </button>
        <button className="sa-cart-pill" onClick={onCart}>
          <Icon name="basket" size={15} />
          <span className="sa-cart-count">{cartCount}</span>
          <span className="sa-cart-total sa-hide-sm">₹{cartSubtotal}</span>
        </button>
      </div>
    </header>
  )
}

// Mobile bottom nav (pf5).
export function SAMobileNav({ tab, onTab }) {
  return (
    <nav className="sa-mnav">
      {TABS.map((t) => (
        <button
          key={t.id}
          className={`sa-mnav-btn ${tab === t.id ? 'active' : ''}`}
          onClick={() => onTab(t.id)}
        >
          <Icon name={t.icon} size={19} />
          <span>{t.short}</span>
        </button>
      ))}
    </nav>
  )
}
