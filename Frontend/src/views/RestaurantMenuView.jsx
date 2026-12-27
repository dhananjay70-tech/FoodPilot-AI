import { useEffect, useMemo, useRef, useState } from 'react'
import Icon from '../components/ui/Icon'
import { ADDRESS_UNAVAILABLE } from '../lib/format'
import FavoriteButton from '../components/ui/FavoriteButton'
import { listRestaurantDishes } from '../services/catalogService'
import { estimateRestaurantEta } from '../services/locationService'
import { addCartItem } from '../services/cartService'
import { useCart } from '../context/CartContext'
import { useLocation } from '../context/LocationContext'

const inr = (v) => `₹${Number(v ?? 0).toFixed(0)}`

// pf7-redesign — categories derived from real dish names only; a section
// renders solely when the restaurant actually serves matching dishes.
const CATEGORY_RULES = [
  { id: 'recommended', label: 'Recommended', special: true },
  { id: 'biryani', label: 'Biryani', re: /biryani|pulao|tehari|fried rice|tawa rice|veg fried rice|egg fried rice|chicken fried rice|mutton fried rice|veg biryani|chicken biryani|mutton biryani|egg biryani|paneer biryani|prawns? biryani|seafood biryani|kidney biryani|family pack/i },
  { id: 'chinese', label: 'Chinese', re: /chinese|manchurian|hakka|schezwan|szechuan|dim sum|wok|noodle|ramen|fried rice|chilli chicken|chilli paneer|gobi manchurian|veg manchurian|spring roll|hot & sour|hot and sour|sweet corn|sg/i },
  { id: 'starters', label: 'Starters', re: /starter|soup|salad|appetizer|chaat|kebab|fries|wings|papad|samosa|pakora|pakoda|paneer tikka|chicken tikka|tikka|crispy|fried|veg momos|steamed momos|chilli|gobi|paneer 65|chicken 65|dry/i },
  { id: 'mains', label: 'Main Course', re: /curry|gravy|main|dal|sabzi|kadhai|rogan|butter chicken|chicken|mutton|paneer|egg|fish|prawn|kofta|handi|mutter|navratan|veg|aloo|bhindi|lauki|tinda|gajar|matar|mushroom|cheese|lassi chicken|butter|makhani|do pyaza|kolhapuri|chettinad|sambar|rasam|kadhi|palak|malai/i },
  { id: 'breads', label: 'Breads', re: /naan|roti|bread|paratha|kulcha|bhatura|rumali|missi|tandoori|cheese naan|garlic|butter naan|plain naan|achari|podil|paper/i },
  { id: 'beverages', label: 'Beverages', re: /beverage|drink|juice|lassi|tea|coffee|shake|soda|smoothie|water|buttermilk|chaas|milk|shake|mocktail|iced|cold coffee|espresso|cappuccino|latte|mojito|lemonade/i },
  { id: 'desserts', label: 'Desserts', re: /dessert|sweet|ice cream|cake|gulab|jalebi|kulfi|pastry|brownie|kheer|payasam|rasgulla|jamun|sandesh|falooda|shrikhand|rabri|sundae|mousse|tiramisu|pancake|waffle|crepe|donut|laddu|barfi|halwa|mysore pak|imarti|modak/i },
]

function categorize(dish) {
  for (const rule of CATEGORY_RULES) {
    if (rule.special) continue
    if (rule.re.test(dish.name || '')) return rule.id
  }
  return 'other'
}

function buildSections(dishes) {
  const rated = dishes.filter((d) => d.rating != null)
  const recommended = [...rated].sort((a, b) => Number(b.rating) - Number(a.rating)).slice(0, 6)
  const recIds = new Set(recommended.map((d) => d.id))
  const buckets = {}
  for (const d of dishes) {
    if (recIds.has(d.id)) continue
    const cat = categorize(d)
    ;(buckets[cat] = buckets[cat] || []).push(d)
  }
  const sections = []
  if (recommended.length) sections.push({ id: 'recommended', label: 'Recommended', items: recommended })
  for (const rule of CATEGORY_RULES) {
    if (rule.special) continue
    if (buckets[rule.id]?.length) sections.push({ id: rule.id, label: rule.label, items: buckets[rule.id] })
  }
  if (buckets.other?.length) sections.push({ id: 'other', label: 'More from the menu', items: buckets.other })
  return sections
}

const SPICE_MAX = 3

function DishCard({ dish }) {
  const { cart, refresh, changeQuantity, removeItem } = useCart()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const cartItem = cart.items.find((i) => i.dish_id === dish.id)
  const qty = cartItem?.quantity || 0
  const unavailable = dish.restaurant_is_open === false

  async function act(fn) {
    setBusy(true); setError('')
    try { await fn() } catch (e) { setError(e.message) } finally { setBusy(false) }
  }
  function add() { act(async () => { await addCartItem(dish.id, 1); await refresh() }) }
  function setQty(q) {
    act(async () => {
      if (q <= 0) await removeItem(cartItem.id)
      else await changeQuantity(cartItem.id, q)
    })
  }

  return (
    <article className={`rmv2-card ${unavailable ? 'is-unavailable' : ''}`}>
      <div className="rmv2-card-info">
        <div className="rmv2-card-badges">
          <span className={`veg-badge veg-${dish.veg_type}`}>{dish.veg_type === 'veg' ? 'Veg' : dish.veg_type === 'egg' ? 'Egg' : 'Non-veg'}</span>
          {dish.jain_friendly && <span className="jain-badge">Jain</span>}
        </div>
        <div className="order-actions">
          <h3 className="rmv2-card-name">{dish.name}</h3>
          <FavoriteButton kind="dishes" id={dish.id} name={dish.name} />
        </div>
        <div className="rmv2-card-meta">
          <span className="rmv2-card-price">{inr(dish.price)}</span>
          {dish.rating != null && <span className="rating">★ {Number(dish.rating).toFixed(1)}</span>}
          {dish.prep_minutes != null && <span className="muted">{dish.prep_minutes} min</span>}
        </div>
        {dish.spice_level > 0 && (
          <div className="rmv2-card-spice" title={`Spice level ${dish.spice_level}`}>
            <span className="muted">Spice</span>
            {Array.from({ length: Math.min(dish.spice_level, SPICE_MAX) }, (_, i) => <i key={i} className="rmv2-chili" />)}
          </div>
        )}
        {dish.allergens?.length > 0 && (
          <div className="allergen-tag"><Icon name="alert" size={11} strokeWidth={2.2} /> Contains: {dish.allergens.join(', ')}</div>
        )}
        {unavailable && <div className="muted rmv-unavailable">Unavailable right now</div>}
        {error && <div className="panel-error">{error}</div>}
      </div>
      <div className="rmv2-card-action">
        {qty === 0 ? (
          <button className="rmv2-add" onClick={add} disabled={busy || unavailable}>
            {busy ? '…' : <>ADD<Icon name="plus" size={12} strokeWidth={2.6} /></>}
          </button>
        ) : (
          <div className="rm-stepper">
            <button onClick={() => setQty(qty - 1)} disabled={busy} aria-label="Decrease quantity"><Icon name="minus" size={11} strokeWidth={2.6} /></button>
            <span>{qty}</span>
            <button onClick={() => setQty(qty + 1)} disabled={busy || qty >= 99} aria-label="Increase quantity"><Icon name="plus" size={11} strokeWidth={2.6} /></button>
          </div>
        )}
      </div>
    </article>
  )
}

// pf7 redesign — Swiggy/Zomato-style menu page: premium cover header,
// sticky category nav with real counts + scroll-spy, floating MENU popup,
// image-first-style dish cards (typographic until real image URLs exist),
// sticky cart bar. All data/cart ops via existing APIs.
export default function RestaurantMenuView({ restaurant, onBack, onCheckout }) {
  const { cart } = useCart()
  const { location } = useLocation()
  const [dishes, setDishes] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [menuQuery, setMenuQuery] = useState('')
  const [eta, setEta] = useState(null)
  const [menuOpen, setMenuOpen] = useState(false)
  const [activeCat, setActiveCat] = useState('all')
  const sectionRefs = useRef({})
  const topRef = useRef(null)
  const menuBtnRef = useRef(null)

  useEffect(() => {
    if (!restaurant) return
    let alive = true
    setLoading(true); setError(''); setDishes([]); setEta(null); setMenuQuery(restaurant.focusDish || ''); setActiveCat('all')
    listRestaurantDishes(restaurant.id, { limit: 100 })
      .then((data) => { if (alive) setDishes(data.items || data || []) })
      .catch((e) => { if (alive) setError(e.message) })
      .finally(() => { if (alive) setLoading(false) })
    estimateRestaurantEta(restaurant.id, location.lat ?? undefined, location.lon ?? undefined)
      .then((est) => { if (alive && est && !est.approximate) setEta(est.total_minutes) })
      .catch(() => {})
    return () => { alive = false }
  }, [restaurant, location.lat, location.lon])

  const sections = useMemo(() => buildSections(dishes), [dishes])

  const q = menuQuery.trim().toLowerCase()
  const visibleSections = q
    ? [{ id: 'results', label: 'Results', items: dishes.filter((d) => (d.name || '').toLowerCase().includes(q)) }]
    : sections

  // Scroll-spy: highlight the nav item for the section in view.
  useEffect(() => {
    if (q || !sections.length) return
    const observer = new IntersectionObserver(
      (entries) => {
        for (const en of entries) {
          if (en.isIntersecting) setActiveCat(en.target.dataset.cat)
        }
      },
      { rootMargin: '-25% 0px -65% 0px' },
    )
    Object.values(sectionRefs.current).forEach((el) => el && observer.observe(el))
    return () => observer.disconnect()
  }, [sections, q])

  // Close the MENU popup on outside click / Escape.
  useEffect(() => {
    if (!menuOpen) return
    function onKey(e) { if (e.key === 'Escape') setMenuOpen(false) }
    function onDown(e) { if (menuBtnRef.current && !menuBtnRef.current.contains(e.target)) setMenuOpen(false) }
    document.addEventListener('keydown', onKey)
    document.addEventListener('mousedown', onDown)
    return () => {
      document.removeEventListener('keydown', onKey)
      document.removeEventListener('mousedown', onDown)
    }
  }, [menuOpen])

  function scrollTo(id) {
    setMenuOpen(false)
    if (id === 'all') {
      setActiveCat('all')
      topRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
      return
    }
    sectionRefs.current[id]?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  if (!restaurant) {
    return (
      <div className="view-header">
        <h1>Restaurant</h1>
        <p className="muted">No restaurant selected.</p>
      </div>
    )
  }

  const outOfArea = Boolean(location.city && restaurant.city && restaurant.city !== location.city)
  const priceLabel = restaurant.price_band ? '₹'.repeat(Math.min(Math.max(restaurant.price_band, 1), 4)) : null
  const thisRestaurantSubtotal = cart.restaurant_subtotals?.find(
    (s) => s.restaurant_id === restaurant.id || s.restaurant_name === restaurant.name,
  )
  const cartCount = thisRestaurantSubtotal?.item_count ?? cart.item_count
  const navItems = [{ id: 'all', label: 'All', count: dishes.length }, ...sections.map((s) => ({ ...s, count: s.items.length }))]

  return (
    <div className="rmv2-page" ref={topRef}>
      <button className="rmv2-back" onClick={onBack}>
        <Icon name="arrowLeft" size={15} /> Back
      </button>

      {/* Premium cover header */}
      <header className="rmv2-hero">
        <div className="rmv2-cover" aria-hidden>{(restaurant.name || '?').slice(0, 1)}</div>
        <div className="rmv2-hero-body">
          <div className="rmv2-hero-top">
            <h1>{restaurant.name}</h1>
            <FavoriteButton kind="restaurants" id={restaurant.id} name={restaurant.name} />
            {restaurant.rating != null && (
              <span className="rmv2-rating"><Icon name="star" size={12} /> {Number(restaurant.rating).toFixed(1)}</span>
            )}
          </div>
          <p className="rmv2-hero-meta">
            {restaurant.cuisine}{restaurant.city ? ` · ${restaurant.city}` : ''} · {ADDRESS_UNAVAILABLE}
            {priceLabel && <> · {priceLabel}</>}
          </p>
          <p className="rmv2-hero-sub">
            {eta != null && <span className="rmv2-eta" title="Estimate: preparation time plus straight-line travel"><Icon name="navigation" size={12} /> est. {eta} min</span>}
            {restaurant.open_hours && <span>{restaurant.open_hours}</span>}
            <span className={restaurant.is_open ? 'rmv2-open' : 'rmv2-closed'}>{restaurant.is_open ? 'Open now' : 'Closed'}</span>
            {location.locality || location.city ? <span>Deliver to {location.locality || location.city}</span> : null}
          </p>
          {restaurant.description && <p className="rmv2-hero-desc">{restaurant.description}</p>}
        </div>
      </header>

      {outOfArea && (
        <div className="panel-error" role="status">
          {restaurant.name} is in {restaurant.city} and does not deliver to {location.city}.
          Change your delivery location to order from it.
        </div>
      )}

      <div className="rmv2-search">
        <Icon name="search" size={15} />
        <input
          type="text"
          placeholder="Search in this menu…"
          value={menuQuery}
          onChange={(e) => setMenuQuery(e.target.value)}
          aria-label="Search menu"
        />
        {menuQuery && (
          <button className="rmv-search-clear" onClick={() => setMenuQuery('')} aria-label="Clear menu search"><Icon name="x" size={12} /></button>
        )}
      </div>

      {/* Sticky category nav — horizontal on mobile, chips on desktop */}
      {!q && navItems.length > 1 && (
        <nav className="rmv2-cats" aria-label="Menu categories">
          {navItems.map((s) => (
            <button
              key={s.id}
              className={`rmv2-cat ${activeCat === s.id ? 'is-active' : ''}`}
              onClick={() => scrollTo(s.id)}
            >
              {s.label}
              <span className="rmv2-cat-count">{s.count}</span>
            </button>
          ))}
        </nav>
      )}

      {error && <div className="panel-error">{error}</div>}
      {loading && (
        <div className="rmv2-skeletons" aria-label="Loading menu">
          {[0, 1, 2, 3, 4].map((i) => <div key={i} className="rmv2-skeleton" />)}
        </div>
      )}

      {!loading && !error && (
        <div className="rmv2-sections">
          {visibleSections.map((s) => (
            <section
              key={s.id}
              className="rmv2-section"
              data-cat={s.id}
              ref={(el) => { sectionRefs.current[s.id] = el }}
            >
              <h3 className="rmv2-section-title">
                {s.label} <span className="muted">({s.items.length})</span>
              </h3>
              <div className="rmv2-dish-grid">
                {s.items.map((d) => <DishCard key={d.id} dish={d} unavailable={outOfArea} />)}
              </div>
            </section>
          ))}
          {visibleSections.every((s) => s.items.length === 0) && (
            <div className="rmv2-empty">
              <Icon name="search" size={26} />
              <p className="muted">No dishes match “{menuQuery}”.</p>
            </div>
          )}
        </div>
      )}

      {/* Floating MENU button + dark category popup */}
      {!loading && sections.length > 0 && (
        <div className="rmv2-menu-fab" ref={menuBtnRef}>
          {menuOpen && (
            <div className="rmv2-menu-popup" role="menu" aria-label="Menu categories">
              <div className="rmv2-menu-popup-title">Menu</div>
              {navItems.map((s) => (
                <button
                  key={s.id}
                  role="menuitem"
                  className={`rmv2-menu-item ${activeCat === s.id ? 'is-active' : ''}`}
                  onClick={() => scrollTo(s.id)}
                >
                  <span>{s.label}</span>
                  <span className="rmv2-menu-count">{s.count}</span>
                </button>
              ))}
            </div>
          )}
          <button
            className={`rmv2-menu-btn ${menuOpen ? 'is-open' : ''}`}
            onClick={() => setMenuOpen((v) => !v)}
            aria-expanded={menuOpen}
            aria-label="Open menu categories"
          >
            <Icon name="list" size={15} />
            <span>MENU</span>
          </button>
        </div>
      )}

      {/* Sticky cart bar */}
      {cart.item_count > 0 && (
        <div className="rmv2-cartbar">
          <div className="rmv2-cartbar-info">
            <strong>{cartCount} item{cartCount === 1 ? '' : 's'}</strong>
            <span className="muted">{inr(thisRestaurantSubtotal?.subtotal ?? cart.items_subtotal)}</span>
          </div>
          <button className="btn-primary" onClick={onCheckout}>View Cart</button>
        </div>
      )}
    </div>
  )
}
