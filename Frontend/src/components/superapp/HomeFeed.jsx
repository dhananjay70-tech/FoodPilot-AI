import Icon from '../ui/Icon'
import { SA_CATEGORIES, SA_AI_MODES } from '../../data/mockSuperApp'
import { RestaurantCard } from './Cards'

const FILTERS = [
  { id: 'all', label: 'All' },
  { id: 'fast', label: 'Fast Delivery' },
  { id: 'rating4', label: 'Rating 4.0+' },
  { id: 'veg', label: 'Pure Veg' },
  { id: 'offers', label: 'Offers' },
  { id: 'ai', label: 'AI Top Pick', ai: true },
  { id: 'under300', label: 'Under ₹300' },
]

const MOOD_CHIPS = [
  { mode: 'under250', emoji: '💸', label: 'Under ₹250' },
  { mode: 'protein', emoji: '💪', label: 'High Protein' },
  { mode: 'latenight', emoji: '🌙', label: 'Late Night Craving' },
  { mode: 'pureveg', emoji: '🌿', label: 'Pure Veg' },
]

const OFFERS = [
  { code: 'PILOT50', tag: 'Top Pick', title: '50% OFF up to ₹100', sub: 'Min ₹199', cls: 'sa-offer-orange' },
  { code: 'FIT120', tag: 'Healthy', title: 'Flat ₹120 OFF', sub: 'Min ₹349', cls: 'sa-offer-dark' },
  { code: 'FREEDEL', tag: 'ONE Exclusive', title: 'FREE DELIVERY', sub: 'Any order', cls: 'sa-offer-green' },
]

// pf5 Home Feed tab: live-order banner, AI craving strip, categories,
// offers carousel, filter pills and the restaurant grid.
export default function HomeFeed({
  liveOrder, onDismissLive, onOpenTracker,
  aiMode, aiReason, onAiMode, onAiReset, onAiSubmit, onSearch,
  category, onCategory,
  filter, onFilter,
  search,
  list, cart, wishlist, onAdd, onQty, onToggleWish, onOpenMenu,
  onCopy, onReset,
}) {
  return (
    <div className="sa-feed">
      {/* Live order tracking banner */}
      {liveOrder && (
        <div className="sa-live-banner">
          <button className="sa-live-dismiss" onClick={onDismissLive} aria-label="Dismiss tracker"><Icon name="x" size={15} /></button>
          <div className="sa-live-main">
            <div className="sa-live-chips">
              <span className="sa-live-chip-live"><span className="sa-pulse-dot" /> Live Order</span>
              <span className="sa-live-id">{liveOrder.id}</span>
              <span className="sa-live-otp">OTP: {liveOrder.otp}</span>
              <span className="sa-live-eta">Arriving in {liveOrder.eta} mins</span>
            </div>
            <p className="sa-live-title">{liveOrder.title}</p>
            <div className="sa-live-progress">
              <div className="sa-live-bar"><span style={{ width: `${liveOrder.progress}%` }} /></div>
              <div className="sa-live-steps">
                <span className="done">✓ Preparing</span>
                <span className="done">✓ Picked Up</span>
                <span className="active">🛵 Arriving in {liveOrder.eta} mins</span>
              </div>
            </div>
          </div>
          <div className="sa-live-rider">
            <span className="sa-avatar">RK</span>
            <span className="sa-rider-meta">
              <strong>Rajesh K. <em>4.9 ★</em></strong>
              <small>Valet • 1.2 km away</small>
            </span>
            <button className="sa-live-track-btn" onClick={onOpenTracker}>View Full Tracker</button>
          </div>
        </div>
      )}

      {/* AI craving strip */}
      <div className="sa-card sa-ai-strip">
        <div className="sa-ai-strip-top">
          <div className="sa-ai-strip-brand">
            <span className="sa-brand-mark sa-brand-mark-xs"><Icon name="sparkles" size={15} /></span>
            <span>
              <strong>AI Craving Strip</strong>
              <small>Instant mood matching</small>
            </span>
          </div>
          <form className="sa-ai-strip-form" onSubmit={(e) => { e.preventDefault(); onAiSubmit(search) }}>
            <input
              placeholder="Tell AI your mood, budget, or protein goal..."
              value={search}
              onChange={(e) => onSearch(e.target.value)}
            />
            <button type="submit">Ask AI</button>
          </form>
        </div>
        <div className="sa-ai-chips">
          {MOOD_CHIPS.map((c) => (
            <button
              key={c.mode}
              className={`sa-mood-chip ${aiMode === c.mode ? 'active' : ''}`}
              onClick={() => onAiMode(aiMode === c.mode ? null : c.mode)}
            >
              {c.emoji} {c.label}
            </button>
          ))}
          {aiMode && <button className="sa-ai-reset" onClick={onAiReset}>Clear AI Match ×</button>}
        </div>
        {aiReason && <p className="sa-ai-reason">✨ {aiReason}</p>}
      </div>

      {/* Categories */}
      <div className="sa-card sa-cats">
        <div className="sa-card-head">
          <h2>What's on your mind?</h2>
          <button className="sa-link" onClick={() => onCategory('all')}>See All</button>
        </div>
        <div className="sa-cat-row">
          {SA_CATEGORIES.map((c) => (
            <button
              key={c.id}
              className={`sa-cat ${category === c.id ? 'active' : ''}`}
              onClick={() => onCategory(c.id)}
            >
              <span className="sa-cat-ring"><img src={c.img} alt={c.name} loading="lazy" /></span>
              <span className="sa-cat-label">{c.name}</span>
            </button>
          ))}
        </div>
      </div>

      {/* Offers & bank deals */}
      <div className="sa-offers">
        <div className="sa-card-head sa-offers-head">
          <h2><Icon name="badgePercent" size={19} className="sa-icon-red" /> Offers &amp; Bank Deals</h2>
          <span className="sa-muted-sm">Tap any ticket to copy</span>
        </div>
        <div className="sa-offers-row">
          {OFFERS.map((o) => (
            <button key={o.code} className={`sa-offer ${o.cls}`} onClick={() => onCopy(o.code)}>
              <span className="sa-offer-tag">{o.tag}</span>
              <strong>{o.title}</strong>
              <small>Code: <b>{o.code}</b> • {o.sub}</small>
            </button>
          ))}
        </div>
      </div>

      {/* Filter pills + grid */}
      <div className="sa-grid-head">
        <div>
          <h2>Restaurants &amp; Signature Dishes</h2>
          <p>Showing {list.length} top spot{list.length === 1 ? '' : 's'} near you</p>
        </div>
        <div className="sa-filters">
          {FILTERS.map((f) => (
            <button
              key={f.id}
              className={`sa-pill ${filter === f.id ? 'active' : ''} ${f.ai ? 'ai' : ''}`}
              onClick={() => onFilter(f.id)}
            >
              {f.ai && '✨ '}{f.label}
            </button>
          ))}
        </div>
      </div>

      {list.length === 0 ? (
        <div className="sa-card sa-empty">
          <Icon name="utensilsCrossed" size={38} className="sa-empty-icon" />
          <p><strong>No matching restaurants found</strong></p>
          <p className="sa-muted-sm">Try clearing your filters or AI craving prompt.</p>
          <button className="sa-primary-btn" onClick={onReset}>Reset Filters</button>
        </div>
      ) : (
        <div className="sa-rest-grid">
          {list.map((r) => (
            <RestaurantCard
              key={r.id}
              r={r}
              qty={cart[r.menu[0].id]?.qty || 0}
              wished={wishlist.has(r.id)}
              onAdd={() => onAdd(r.menu[0])}
              onQty={(d) => onQty(r.menu[0].id, d)}
              onToggleWish={() => onToggleWish(r.id)}
              onOpenMenu={() => onOpenMenu(r.id)}
            />
          ))}
        </div>
      )}
    </div>
  )
}
