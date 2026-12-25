import { useEffect, useMemo, useState } from 'react'
import {
  listRestaurants, listDishes, getRestaurantEta,
} from '../services/catalogService'
import { listOrders } from '../services/orderService'
import { addCartItem } from '../services/cartService'
import { useCart } from '../context/CartContext'
import { useAuth } from '../context/AuthContext'
import Icon from '../components/ui/Icon'
import DishCard from '../components/restaurant/DishCard'

const inr = (v) => `₹${Number(v ?? 0).toFixed(2).replace(/\.00$/, '')}`
const inr0 = (v) => `₹${Math.round(Number(v ?? 0)).toLocaleString('en-IN')}`
const num = (v) => Number(v ?? 0)

const img = (id, w = 200) =>
  `https://images.unsplash.com/${id}?auto=format&fit=crop&w=${w}&q=80`

// Category circles map to REAL dataset cuisines (verified against
// GET /api/v1/restaurants). Clicking filters Explore Food by cuisine.
const DASH_CATEGORIES = [
  { cuisine: 'Biryani', name: 'Biryani', img: img('photo-1563379091339-03b21ab4a4f8') },
  { cuisine: 'North Indian', name: 'North Indian', img: img('photo-1567188040759-fb8a883dc6d8') },
  { cuisine: 'South Indian', name: 'South Indian', img: img('photo-1668236543090-82eba5ee5976') },
  { cuisine: 'Chinese', name: 'Chinese', img: img('photo-1525755662777-3f00b6d095ac') },
  { cuisine: 'Healthy', name: 'Healthy', img: img('photo-1546069901-ba9599a7e63c') },
  { cuisine: 'Seafood', name: 'Seafood', img: img('photo-1559742811-822873691521') },
  { cuisine: 'Street Food', name: 'Street Food', img: img('photo-1504674900247-0877df9cc836') },
  { cuisine: 'Desserts', name: 'Desserts', img: img('photo-1551024601-bec78aea704b') },
]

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
  const [orders, setOrders] = useState({ items: [], total: 0 })
  const [restTotal, setRestTotal] = useState(0)
  const [openCount, setOpenCount] = useState(0)
  const [topRestaurants, setTopRestaurants] = useState([])
  const [etas, setEtas] = useState({})
  const [topDishes, setTopDishes] = useState([])
  const [prompt, setPrompt] = useState('')
  const [reorderBusy, setReorderBusy] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const profile = user?.profile || {}
  const displayName = profile.full_name || user?.email?.split('@')[0] || 'there'

  useEffect(() => {
    let alive = true
    async function load() {
      setLoading(true); setError('')
      try {
        const [ord, restProbe, restPage1, restPage2, recommended, dishes] = await Promise.all([
          listOrders({ limit: 100 }),
          listRestaurants({ limit: 1 }),
          listRestaurants({ limit: 100, offset: 0 }),
          listRestaurants({ limit: 100, offset: 100 }),
          listRestaurants({ sort: 'rating', isOpen: true, limit: 4 }),
          listDishes({ sort: 'rating', limit: 8 }),
        ])
        if (!alive) return
        setOrders({ items: ord.items || [], total: ord.total ?? (ord.items || []).length })
        setRestTotal(restProbe.total ?? 0)
        const allRest = [...(restPage1.items || []), ...(restPage2.items || [])]
        setOpenCount(allRest.filter((r) => r.is_open).length)
        const recs = recommended.items || []
        setTopRestaurants(recs)
        setTopDishes(dishes.items || [])
        const etaResults = await Promise.all(
          recs.map((r) => getRestaurantEta(r.source_id || r.id).catch(() => null))
        )
        if (!alive) return
        const map = {}
        recs.forEach((r, i) => { if (etaResults[i]) map[r.id] = etaResults[i] })
        setEtas(map)
      } catch (e) {
        if (alive) setError(e.message)
      } finally {
        if (alive) setLoading(false)
      }
    }
    load()
    return () => { alive = false }
  }, [])

  const metrics = useMemo(() => {
    const items = orders.items || []
    const now = new Date()
    const monthKey = (d) => `${d.getFullYear()}-${d.getMonth()}`
    const curKey = monthKey(now)

    const buckets = []
    for (let i = 5; i >= 0; i--) {
      const d = new Date(now.getFullYear(), now.getMonth() - i, 1)
      buckets.push({ key: monthKey(d), label: d.toLocaleString('en', { month: 'short' }), count: 0, spend: 0 })
    }
    const byKey = Object.fromEntries(buckets.map((b) => [b.key, b]))

    let curSpend = 0, curCount = 0, totalSpend = 0
    for (const o of items) {
      const spend = num(o.total_amount)
      totalSpend += spend
      const b = byKey[monthKey(new Date(o.created_at))]
      if (b) { b.spend += spend; b.count += 1 }
      if (monthKey(new Date(o.created_at)) === curKey) { curSpend += spend; curCount += 1 }
    }

    const active = items.find((o) => ACTIVE_STATUSES.includes(o.status)) || null
    const reorderItems = []
    for (const o of items) {
      if (o.status !== 'delivered') continue
      for (const it of o.items || []) {
        if (it.dish_id && reorderItems.length < 4) {
          reorderItems.push({ ...it, orderId: o.id })
        }
      }
      if (reorderItems.length >= 4) break
    }

    return {
      buckets, totalOrders: orders.total, totalSpend, curSpend, curCount,
      active, reorderItems, recent: items.slice(0, 4),
      truncated: orders.total > items.length,
    }
  }, [orders])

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
    try {
      await addCartItem(item.dish_id, item.quantity || 1)
      await refresh()
      onNavigate('cart')
    } finally {
      setReorderBusy(null)
    }
  }

  if (loading && orders.items.length === 0) {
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
          <div className="kpi-sub"><span className="muted">{metrics.curCount} this month</span></div>
          <SparkBars values={metrics.buckets.map((b) => b.count)} />
        </article>

        <article className="kpi-card">
          <div className="kpi-top">
            <span className="kpi-label">Total Spending</span>
            <Icon name="trending" size={17} className="kpi-icon" />
          </div>
          <div className="kpi-value">{inr0(metrics.totalSpend)}</div>
          <div className="kpi-sub">
            <span className="muted">{inr0(metrics.curSpend)} this month</span>
            {metrics.truncated && <span className="muted kpi-note"> · latest {orders.items.length} orders</span>}
          </div>
          <SparkBars values={metrics.buckets.map((b) => b.spend)} color="#EF4444" />
        </article>

        <article className="kpi-card">
          <div className="kpi-top">
            <span className="kpi-label">Total Saved</span>
            <Icon name="badgePercent" size={17} className="kpi-icon" />
          </div>
          <div className="kpi-value kpi-empty">—</div>
          <div className="kpi-sub"><span className="muted">Not tracked by backend yet</span></div>
          <SparkBars values={metrics.buckets.map(() => 0)} />
        </article>

        <article className="kpi-card">
          <div className="kpi-top">
            <span className="kpi-label">Avg Delivery Time</span>
            <Icon name="clock" size={17} className="kpi-icon" />
          </div>
          <div className="kpi-value kpi-empty">—</div>
          <div className="kpi-sub"><span className="muted">Not tracked by backend yet</span></div>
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
          {DASH_CATEGORIES.map((c) => (
            <button key={c.cuisine} className="db-cat" onClick={() => onExploreCategory(c.cuisine)}>
              <span className="db-cat-img"><img src={c.img} alt={c.name} loading="lazy" /></span>
              <span className="db-cat-name">{c.name}</span>
            </button>
          ))}
        </div>
      </section>

      {/* ---------- monthly spend ---------- */}
      <section className="dash-card db-spend">
        <div className="dash-card-head">
          <div>
            <h3>Monthly Food Spend</h3>
            <p className="muted db-card-sub">Last 6 months · {openCount} of {restTotal} restaurants open now</p>
          </div>
        </div>
        <SpendChart buckets={metrics.buckets} />
        <p className="muted db-card-note">Nutrition tracking isn't part of the backend yet — spend is computed from your real orders.</p>
      </section>

      {/* ---------- content grid ---------- */}
      <div className="dash-grid">
        {/* quick reorder — real dish_ids from delivered orders */}
        <section className="dash-card">
          <div className="dash-card-head">
            <h3>Quick Reorder</h3>
            <button className="link-btn" onClick={onViewOrders}>Order history</button>
          </div>
          {metrics.reorderItems.length === 0 ? (
            <p className="muted">No delivered orders yet — your past meals will appear here for one-tap reorder.</p>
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
                    <span className="muted">{r.cuisine} · {r.city} · ★ {r.rating}</span>
                  </div>
                  <div className="rec-meta">
                    {eta && <span className="rec-eta"><Icon name="clock" size={12} /> ~{eta.total_minutes} min</span>}
                    <button className="btn-ghost btn-sm" onClick={() => onViewMenu(r)}>View Menu</button>
                  </div>
                </div>
              )
            })}
            {topRestaurants.length === 0 && <p className="muted">No open restaurants found.</p>}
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
            {topDishes.length === 0 && <p className="muted">No dishes found.</p>}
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
