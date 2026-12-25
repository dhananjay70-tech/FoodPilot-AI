import Icon from '../ui/Icon'
import { LOCATIONS } from '../../data/mockMenu'

// Sticky light navbar (pf4): location picker, live search, links, cart.
export default function LandingNavbar({
  location, onLocation, search, onSearch, cartCount, onSignIn, onOpenCart,
}) {
  return (
    <header className="lp-nav">
      <div className="lp-nav-inner">
        <div className="lp-nav-left">
          <a className="lp-brand" href="#lp-top" aria-label="FoodPilot AI home">
            <span className="lp-brand-mark"><Icon name="flame" size={20} strokeWidth={1.8} /></span>
            <span className="lp-brand-name">Food Pilot <em>AI</em></span>
          </a>
          <label className="lp-location">
            <Icon name="mapPin" size={15} />
            <select value={location} onChange={(e) => onLocation(e.target.value)} aria-label="Select delivery location">
              {LOCATIONS.map((l) => <option key={l} value={l}>{l}</option>)}
            </select>
          </label>
        </div>

        <div className="lp-search">
          <Icon name="search" size={15} className="lp-search-icon" />
          <input
            type="text"
            placeholder="Search for biryani, pizza, paneer, or ask Food Pilot AI..."
            value={search}
            onChange={(e) => onSearch(e.target.value)}
            aria-label="Search dishes"
          />
          {search && (
            <button className="lp-search-clear" onClick={() => onSearch('')} aria-label="Clear search">
              <Icon name="x" size={14} />
            </button>
          )}
        </div>

        <nav className="lp-nav-right">
          <a className="lp-nav-link" href="#lp-ai"><Icon name="sparkles" size={14} /> AI Pilot</a>
          <a className="lp-nav-link" href="#lp-offers"><Icon name="badgePercent" size={14} /> Offers</a>
          <button className="lp-nav-link lp-nav-signin" onClick={onSignIn}>
            <Icon name="user" size={14} /> Sign In
          </button>
          <button className="lp-cart-btn" onClick={onOpenCart}>
            <Icon name="basket" size={15} />
            <span className="lp-cart-btn-label">Cart</span>
            <span className="lp-cart-badge">{cartCount}</span>
          </button>
        </nav>
      </div>
    </header>
  )
}
