import { lazy, Suspense, useEffect, useMemo, useState } from 'react'
import {
  listRestaurants, listDishes, listCuisines,
} from '../services/catalogService'
import { listOrders, getOrderStats } from '../services/orderService'
import { estimateRestaurantEta } from '../services/locationService'
import { useLocation } from '../context/LocationContext'
import { addCartItem } from '../services/cartService'
import { useCart } from '../context/CartContext'
import { ADDRESS_UNAVAILABLE } from '../lib/format'
import { useAuth } from '../context/AuthContext'
import Icon from '../components/ui/Icon'
import DishCard from '../components/restaurant/DishCard'

// Decorative idle particle figure for the AI assistant card.
const ParticleAgent = lazy(() =>
  import('../components/ui/ParticleAgent').then((m) => ({ default: m.ParticleAgent }))
)

const inr = (v) => `₹${Number(v ?? 0).toFixed(2).replace(/\.00$/, '')}`
const inr0 = (v) => `₹${Math.round(Number(v ?? 0)).toLocaleString('en-IN')}`
const num = (v) => Number(v ?? 0)

const img = (id, w = 200) =>
  `https://images.unsplash.com/${id}?auto=format&fit=crop&w=${w}&q=80`

// Decorative pictures by cuisine. The list of cuisines comes from the API; one
// without a picture here gets an icon.
const CUISINE_ART = {
  Biryani: img('photo-1563379091339-03b21ab4a4f8'),
  'North Indian': img('photo-1567188040759-fb8a883dc6d8'),
  'South Indian': img('photo-1668236543090-82eba5ee5976'),
  Chinese: img('photo-1525755662777-3f00b6d095ac'),
  Healthy: img('photo-1546069901-ba9599a7e63c'),
  Seafood: img('photo-1559742811-822873691521'),
  'Street Food': img('photo-1504674900247-0877df9cc836'),
  Desserts: img('photo-1551024601-bec78aea704b'),
}

const QUICK_PROMPTS = [
  'Find vegetarian food near me',
  'Recommend food under my budget',
  'Find Jain-friendly restaurants',
  'What should I order for dinner?',
]

const ACTIVE_STATUSES = ['placed', 'confirmed', 'preparing', 'out_for_delivery']

const STATUS_LABEL = {
  placed: 'Placed', confirmed: 'Confirmed', preparing: 'Preparing',
  out_for_delivery: 'Out for delivery', delivered: 'Delivered', cancelled: 'Cancelled',
}

function SparkBars({ values, color = '#FF8A00' }) {
  const max = Math.max(...values, 1)
  return (
    <div className="spark-bars" aria-hidden>
      {values.map((v, i) => (
        <span key={i} style={{ height: `${Math.max(8, (v / max) * 100)}%`, background: v ? color : '#eef1f5' }} />
      ))}
    </div>
  )
}

function Monogram({ name }) {
  const initials = (name || '?').split(/\s+/).map((w) => w[0]).slice(0, 2).join('').toUpperCase()
  return <span className="rest-monogram" aria-hidden>{initials}</span>
}

function SpendChart({ buckets }) {
  const w = 560, h = 200, pad = 28
  const max = Math.max(...buckets.map((b) => b.spend), 1)
  const bw = (w - pad * 2) / Math.max(buckets.length, 1)
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="db-chart" role="img" aria-label="Monthly food spend bar chart">
      {[0, 0.5, 1].map((f) => {
        const y = h - pad - f * (h - pad * 2)
        return <line key={f} x1={pad} x2={w - pad} y1={y} y2={y} stroke="#eef1f5" strokeWidth="1" />
      })}
      {buckets.map((b, i) => {
        const bh = (b.spend / max) * (h - pad * 2)
        const x = pad + i * bw + bw * 0.2
        return (
          <g key={b.key}>
            <rect x={x} y={h - pad - bh} width={bw * 0.6} height={Math.max(bh, 2)} rx="7" fill="url(#dbBarGrad)" />
            <text x={pad + i * bw + bw / 2} y={h - 8} textAnchor="middle" fontSize="10" fontWeight="700" fill="#7A8494">{b.label}</text>
          </g>
        )
      })}
      <defs>
        <linearGradient id="dbBarGrad" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#FF8A00" />
          <stop offset="100%" stopColor="#EF4444" />
        </linearGradient>
      </defs>
    </svg>
  )
}

// pf5 dashboard — light premium redesign. Every metric comes from real
// APIs; unsupported metrics (savings, delivery time, nutrition) render
// honest empty states instead of invented numbers.
export default function DashboardView({ onNavigate, onAskAgent, onViewMenu, onViewOrders, onExploreCategory }) {
  const { user } = useAuth()
  const { cart, refresh } = useCart()
  const { location } = useLocation()
  const [orders, setOrders] = useState([]) // newest first
  const [stats, setStats] = useState(null) // totals over all orders
  const [restTotal, setRestTotal] = useState(0)
  const [openCount, setOpenCount] = useState(0)
  const [topRestaurants, setTopRestaurants] = useState([])
  const [etas, setEtas] = useState({})
  const [topDishes, setTopDishes] = useState([])
  const [prompt, setPrompt] = useState('')
  const [cuisines, setCuisines] = useState([])
  useEffect(() => { listCuisines().then(setCuisines).catch(() => {}) }, [])
  const [reorderBusy, setReorderBusy] = useState(null)
  const [reorderError, setReorderError] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const profile = user?.profile || {}
  const displayName = profile.full_name || user?.email?.split('@')[0] || 'there'

  useEffect(() => {
    let alive = true
    async function load() {
      setLoading(true); setError('')
      try {
        const [ord, totals, all, open, recommended, dishes] = await Promise.all([
          listOrders({ limit: 20 }),
          getOrderStats(),
          listRestaurants({ city: location.city, limit: 1 }),
          listRestaurants({ city: location.city, isOpen: true, limit: 1 }),
          listRestaurants({ city: location.city, sort: 'rating', isOpen: true, limit: 4 }),
          listDishes({ city: location.city, sort: 'rating', limit: 8 }),
        ])
        if (!alive) return
        setOrders(ord.items || [])
        setStats(totals)
        setRestTotal(all.total ?? 0)
        setOpenCount(open.total ?? 0)
        setTopRestaurants(recommended.items || [])
        setTopDishes(dishes.items || [])
      } catch (e) {
        if (alive) setError(e.message)
      } finally {
        if (alive) setLoading(false)
      }
    }
    load()
    return () => { alive = false }
  }, [location.city])

  // delivery estimates need real coordinates; without them none is shown
  useEffect(() => {
    const { lat, lon } = location
    setEtas({})
    if (lat == null || lon == null) return
    let alive = true
    Promise.all(topRestaurants.map((r) =>
      estimateRestaurantEta(r.source_id || r.id, lat, lon)
        .then((est) => (est.approximate ? null : [r.id, est]))
        .catch(() => null),
    )).then((found) => { if (alive) setEtas(Object.fromEntries(found.filter(Boolean))) })
    return () => { alive = false }
  }, [topRestaurants, location.lat, location.lon])

  const metrics = useMemo(() => {
    const buckets = (stats?.monthly || []).map((m) => {
      const [year, month] = m.month.split('-').map(Number)
      return {
        key: m.month, count: m.orders, spend: num(m.spent),
        label: new Date(year, month - 1, 1).toLocaleString('en', { month: 'short' }),
      }
    })
    const current = buckets[buckets.length - 1]

    const active = orders.find((o) => ACTIVE_STATUSES.includes(o.status)) || null
    const reorderItems = []
    const seen = new Set()
    for (const o of orders) {
      if (o.status === 'cancelled') continue
      for (const it of o.items || []) {
        if (it.dish_id && !seen.has(it.dish_id) && reorderItems.length < 4) {
          seen.add(it.dish_id)
          reorderItems.push({ ...it, orderId: o.id })
        }
      }
    }

    return {
      buckets,
      totalOrders: stats ? stats.order_count : '—',
      totalSpend: stats ? inr0(stats.total_spent) : '—',
      totalSaved: stats ? inr0(stats.total_saved) : '—',
      cancelled: stats?.cancelled_count || 0,
      curSpend: current?.spend || 0,
      curCount: current?.count || 0,
      active, reorderItems, recent: orders.slice(0, 4),
    }
  }, [orders, stats])

  const hour = new Date().getHours()
  const greeting = hour < 12 ? 'Good morning' : hour < 17 ? 'Good afternoon' : 'Good evening'

  function askAI(text) {
    const t = (text ?? prompt).trim()
    if (!t) return
    setPrompt('')
    onAskAgent(t)
  }

  async function reorder(item) {
    setReorderBusy(item.dish_id)
    setReorderError('')
    try {
      await addCartItem(item.dish_id, item.quantity || 1)
      await refresh()
      onNavigate('cart')
    } catch (e) {
      setReorderError(`${item.dish_name}: ${e.message}`)
    } finally {
      setReorderBusy(null)
    }
  }

  if (loading) {
    return <div className="view-pad"><div className="muted">Loading dashboard…</div></div>
  }

  return (
    <div className="dash">
      {error && <div className="panel-error">{error}</div>}

      {/* ---------- hero ---------- */}
      <section className="db-hero">
        <div className="db-hero-text">
          <p className="db-hero-hi">{greeting}, {displayName}</p>
          <h1>What are you craving today?</h1>
          <p className="db-hero-sub">
            Let FoodPilot AI match meals to your preferences, diet and budget.
          </p>
        </div>
        <form className="db-hero-form" onSubmit={(e) => { e.preventDefault(); askAI() }}>
          <input
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            placeholder="e.g. Something high-protein under ₹300…"
            aria-label="Ask FoodPilot AI"
          />
          <button type="submit" className="db-hero-btn">
            <Icon name="spark" size={15} strokeWidth={2.2} /> Ask AI Agent
          </button>
        </form>
        <div className="db-hero-chips">
          {QUICK_PROMPTS.map((p) => (
            <button key={p} className="db-chip" onClick={() => askAI(p)}>{p}</button>
          ))}
        </div>
      </section>

      {/* ---------- live order banner (real active order only) ---------- */}
      {metrics.active && (
        <button className="db-live" onClick={() => onViewOrders()}>
          <span className="db-live-dot" />
          <span className="db-live-info">
            <strong>Order {String(metrics.active.id).slice(0, 8)}</strong>
            <span>
              {metrics.active.items?.[0]?.restaurant_name || 'Restaurant'} · {STATUS_LABEL[metrics.active.status] || metrics.active.status} · {inr0(metrics.active.total_amount)}
            </span>
          </span>
          <span className="db-live-cta">Track Order <Icon name="trending" size={13} /></span>
        </button>
      )}

      {/* ---------- KPI cards ---------- */}
      <section className="kpi-grid" aria-label="Key metrics">
        <article className="kpi-card">
          <div className="kpi-top">
            <span className="kpi-label">Total Orders</span>
            <Icon name="box" size={17} className="kpi-icon" />
          </div>
          <div className="kpi-value">{metrics.totalOrders}</div>
          <div className="kpi-sub"><span className="muted">{metrics.curCount} this month{metrics.cancelled > 0 && ` · ${metrics.cancelled} cancelled not counted`}</span></div>
          <SparkBars values={metrics.buckets.map((b) => b.count)} />
        </article>

        <article className="kpi-card">
          <div className="kpi-top">
            <span className="kpi-label">Total Spending</span>
            <Icon name="trending" size={17} className="kpi-icon" />
          </div>
          <div className="kpi-value">{metrics.totalSpend}</div>
          <div className="kpi-sub">
            <span className="muted">{inr0(metrics.curSpend)} this month</span>
          </div>
          <SparkBars values={metrics.buckets.map((b) => b.spend)} color="#EF4444" />
        </article>

        <article className="kpi-card">
          <div className="kpi-top">
            <span className="kpi-label">Total Saved</span>
            <Icon name="badgePercent" size={17} className="kpi-icon" />
          </div>
          <div className="kpi-value">{metrics.totalSaved}</div>
          <div className="kpi-sub"><span className="muted">With coupons</span></div>
          <SparkBars values={metrics.buckets.map(() => 0)} />
        </article>

        <article className="kpi-card">
          <div className="kpi-top">
            <span className="kpi-label">Avg Delivery Time</span>
            <Icon name="clock" size={17} className="kpi-icon" />
          </div>
          <div className="kpi-value kpi-empty">—</div>
          <div className="kpi-sub"><span className="muted">Coming soon</span></div>
          <SparkBars values={metrics.buckets.map(() => 0)} />
        </article>
      </section>

      {/* ---------- categories (real cuisines) ---------- */}
      <section className="db-cats" aria-label="Food categories">
        <div className="db-cats-head">
          <h2>What are you in the mood for?</h2>
          <button className="link-btn" onClick={() => onNavigate('explore')}>Explore all</button>
        </div>
        <div className="db-cat-row">
          {cuisines.map((c) => (
            <button key={c} className="db-cat" onClick={() => onExploreCategory(c)}>
              <span className="db-cat-img lp-cat-icon">
                {CUISINE_ART[c] ? <img src={CUISINE_ART[c]} alt="" loading="lazy" /> : <Icon name="utensils" size={22} />}
              </span>
              <span className="db-cat-name">{c}</span>
            </button>
          ))}
        </div>
      </section>

      {/* ---------- monthly spend ---------- */}
      <section className="dash-card db-spend">
        <div className="dash-card-head">
          <div>
            <h3>Monthly Food Spend</h3>
            <p className="muted db-card-sub">Last 6 months · {openCount} of {restTotal} restaurants{location.city && ` in ${location.city}`} open now</p>
          </div>
        </div>
        <SpendChart buckets={metrics.buckets} />
        <p className="muted db-card-note">Nutrition tracking isn't part of the backend yet — spend is computed from your real orders.</p>
      </section>

      {/* ---------- AI assistant card (p9) ---------- */}
      <section className="dash-card db-ai-card">
        <div className="db-ai-text">
          <h3>Your Personal AI Food Assistant</h3>
          <p className="muted">
            Ask in plain English, Hindi or Hinglish — find restaurants, check
            menus, manage your cart and track orders. Voice input and spoken
            replies supported.
          </p>
          <div className="db-ai-actions">
            <button className="db-hero-btn" onClick={() => onNavigate('agent')}>
              <Icon name="spark" size={15} strokeWidth={2.2} /> Ask AI Agent
            </button>
            <button className="btn-ghost" onClick={() => onNavigate('agent')}>
              Continue conversation
            </button>
          </div>
          <div className="db-ai-chips">
            {QUICK_PROMPTS.map((p) => (
              <button key={p} className="db-chip" onClick={() => askAI(p)}>{p}</button>
            ))}
          </div>
        </div>
        <div className="db-ai-visual" aria-hidden>
          <Suspense fallback={<div className="visual-fallback" />}>
            <ParticleAgent state="idle" className="agent-canvas" />
          </Suspense>
        </div>
      </section>

      {/* ---------- content grid ---------- */}
      <div className="dash-grid">
        {/* quick reorder — real dish_ids from delivered orders */}
        <section className="dash-card">
          <div className="dash-card-head">
            <h3>Quick Reorder</h3>
            <button className="link-btn" onClick={onViewOrders}>Order history</button>
          </div>
          {reorderError && <div className="panel-error">{reorderError}</div>}
          {metrics.reorderItems.length === 0 ? (
            <p className="muted">No orders yet — dishes you order will appear here to add again.</p>
          ) : (
            <div className="reorder-list">
              {metrics.reorderItems.map((it) => (
                <div key={`${it.orderId}-${it.id}`} className="reorder-row">
                  <div className="reorder-info">
                    <strong>{it.dish_name}</strong>
                    <span className="muted">{it.restaurant_name} · {it.quantity}×</span>
                  </div>
                  <button
                    className="btn-ghost btn-small"
                    disabled={reorderBusy === it.dish_id}
                    onClick={() => reorder(it)}
                  >
                    {reorderBusy === it.dish_id ? '…' : 'Reorder'}
                  </button>
                </div>
              ))}
            </div>
          )}
        </section>

        {/* recommended restaurants */}
        <section className="dash-card">
          <div className="dash-card-head">
            <h3>Recommended Restaurants</h3>
            <button className="link-btn" onClick={() => onNavigate('restaurants')}>See all</button>
          </div>
          <div className="rec-list">
            {topRestaurants.map((r) => {
              const eta = etas[r.id]
              return (
                <div key={r.id} className="rec-row">
                  <Monogram name={r.name} />
                  <div className="rec-info">
                    <strong>{r.name}</strong>
                    <span className="muted">{r.cuisine} · {r.city} · {ADDRESS_UNAVAILABLE} · ★ {r.rating}</span>
                  </div>
                  <div className="rec-meta">
                    {eta && <span className="rec-eta" title="Estimate: preparation time plus straight-line travel"><Icon name="clock" size={12} /> est. {eta.total_minutes} min</span>}
                    <button className="btn-ghost btn-sm" onClick={() => onViewMenu(r)}>View Menu</button>
                  </div>
                </div>
              )
            })}
            {topRestaurants.length === 0 && <p className="muted">No open restaurants found{location.city && ` in ${location.city}`}.</p>}
          </div>
        </section>

        {/* popular dishes */}
        <section className="dash-card">
          <div className="dash-card-head">
            <h3>Popular Dishes</h3>
            <button className="link-btn" onClick={() => onNavigate('explore')}>Explore</button>
          </div>
          <div className="dish-list-compact">
            {topDishes.slice(0, 5).map((d) => (
              <DishCard key={d.id} dish={d} />
            ))}
            {topDishes.length === 0 && <p className="muted">No dishes found{location.city && ` in ${location.city}`}.</p>}
          </div>
        </section>

        {/* recent orders */}
        <section className="dash-card">
          <div className="dash-card-head">
            <h3>Recent Orders</h3>
            <button className="link-btn" onClick={onViewOrders}>View all</button>
          </div>
          <ul className="recent-orders">
            {metrics.recent.map((o) => (
              <li key={o.id}>
                <div>
                  <strong>{o.items?.[0]?.dish_name || 'Order'}</strong>
                  <span className="muted"> · {new Date(o.created_at).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' })}</span>
                </div>
                <div className="ro-right">
                  <span>{inr(o.total_amount)}</span>
                  <span className={`act-status st-${o.status}`}>{STATUS_LABEL[o.status] || o.status}</span>
                </div>
              </li>
            ))}
            {metrics.recent.length === 0 && <li className="muted">No orders yet — ask the assistant to get started.</li>}
          </ul>
        </section>
      </div>
    </div>
  )
}
