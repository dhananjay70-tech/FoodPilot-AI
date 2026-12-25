import { useCallback, useMemo, useRef, useState } from 'react'
import { SARail, SAHeader, SAMobileNav } from '../components/superapp/Chrome'
import HomeFeed from '../components/superapp/HomeFeed'
import { MenuModal } from '../components/superapp/Cards'
import { OrdersTab, PlannerTab, SavedTab, InsightsTab } from '../components/superapp/Tabs'
import { SACartDrawer, TrackerModal, SAToast } from '../components/superapp/Overlays'
import {
  SA_RESTAURANTS, SA_ORDERS, SA_AI_MODES, SA_LOCATIONS,
} from '../data/mockSuperApp'

function filtered(list, { category, filter, aiMode, search }) {
  const q = (search || '').toLowerCase().trim()
  return list.filter((r) => {
    if (category !== 'all' && r.category !== category) return false
    if (filter === 'fast' && r.time > 22) return false
    if (filter === 'rating4' && r.rating < 4.4) return false
    if (filter === 'veg' && !r.isVeg) return false
    if (filter === 'offers' && !r.discount) return false
    if (filter === 'ai' && r.aiMatch < 95) return false
    if (filter === 'under300' && r.price > 250) return false
    if (aiMode === 'under250' && r.price > 250) return false
    if (aiMode === 'protein' && r.protein < 24) return false
    if (aiMode === 'latenight' && !['Pizza', 'Burgers', 'Momos', 'Desserts'].includes(r.category)) return false
    if (aiMode === 'pureveg' && !r.isVeg) return false
    if (q && !`${r.name} ${r.category} ${r.aiTag}`.toLowerCase().includes(q)) return false
    return true
  })
}

// pf5 super-app — self-contained demo view (mock data) added alongside the
// real backend-powered app. All cart/order/planner state is local to this
// view; nothing touches the FastAPI cart.
export default function SuperAppView({ onExit }) {
  const [tab, setTab] = useState('home')
  const [location, setLocation] = useState(SA_LOCATIONS[0])
  const [search, setSearch] = useState('')
  const [category, setCategory] = useState('all')
  const [filter, setFilter] = useState('all')
  const [aiMode, setAiMode] = useState(null)
  const [aiReason, setAiReason] = useState('')
  const [wishlist, setWishlist] = useState(() => new Set(['r1', 'r2']))
  const [cart, setCart] = useState({})
  const [coupon, setCoupon] = useState(null)
  const [tip, setTip] = useState(0)
  const [plannerIdx, setPlannerIdx] = useState(0)
  const [orders, setOrders] = useState(SA_ORDERS)
  const [liveOrder, setLiveOrder] = useState(null)
  const [menuFor, setMenuFor] = useState(null)
  const [drawerOpen, setDrawerOpen] = useState(false)
  const [trackerOpen, setTrackerOpen] = useState(false)
  const [toast, setToast] = useState('')
  const toastTimer = useRef(null)

  const showToast = useCallback((msg) => {
    setToast(msg)
    clearTimeout(toastTimer.current)
    toastTimer.current = setTimeout(() => setToast(''), 2600)
  }, [])

  const list = useMemo(
    () => filtered(SA_RESTAURANTS, { category, filter, aiMode, search }),
    [category, filter, aiMode, search],
  )
  const searchHits = useMemo(() => {
    const q = search.toLowerCase().trim()
    if (!q) return []
    return SA_RESTAURANTS.filter((r) => `${r.name} ${r.category}`.toLowerCase().includes(q)).slice(0, 6)
  }, [search])

  const cartCount = Object.values(cart).reduce((s, x) => s + x.qty, 0)
  const cartSubtotal = Object.values(cart).reduce((s, x) => s + x.price * x.qty, 0)
  const saved = SA_RESTAURANTS.filter((r) => wishlist.has(r.id))

  // ---------- actions ----------

  function goTab(t) { setTab(t); window.scrollTo({ top: 0 }) }
  function focusAI() {
    goTab('home')
    setTimeout(() => document.getElementById('sa-ai-strip')?.scrollIntoView({ behavior: 'smooth', block: 'center' }), 80)
  }

  function addToCart(item) {
    setCart((c) => ({ ...c, [item.id]: c[item.id] ? { ...c[item.id], qty: c[item.id].qty + 1 } : { ...item, qty: 1 } }))
    showToast(`Added ${item.name} to cart`)
  }
  function addCardItem(x) {
    // Accepts either a restaurant (reorder path) or a menu item (card path).
    const isRestaurant = Array.isArray(x.menu)
    const rest = isRestaurant ? x : SA_RESTAURANTS.find((r) => r.menu.some((m) => m.id === x.id))
    const m = isRestaurant ? x.menu[0] : x
    addToCart({ id: m.id, name: m.name, restaurant: rest?.name || 'Food Pilot', price: m.price, isVeg: m.isVeg })
  }
  function changeQty(id, delta) {
    setCart((c) => {
      const next = { ...c }
      if (!next[id]) return c
      next[id] = { ...next[id], qty: next[id].qty + delta }
      if (next[id].qty <= 0) delete next[id]
      return next
    })
  }
  function addUpsell(u) {
    setCart((c) => ({ ...c, [u.id]: c[u.id] ? { ...c[u.id], qty: c[u.id].qty + 1 } : { id: u.id, name: u.name, restaurant: 'Food Pilot Add-on', price: u.price, isVeg: true, qty: 1 } }))
    showToast(`Added ${u.name} to cart`)
  }

  function toggleWish(id) {
    setWishlist((w) => {
      const next = new Set(w)
      if (next.has(id)) { next.delete(id); showToast('Removed from Saved') }
      else { next.add(id); showToast('Added to Saved') }
      return next
    })
  }

  function setAiModeMode(mode) {
    setAiMode(mode)
    setAiReason(mode ? SA_AI_MODES[mode] : '')
  }
  function aiSubmit(q) {
    const v = (q ?? search).trim()
    if (!v) return
    setSearch(v)
    setAiReason(`AI matched dishes for "${v}"`)
  }

  function applyCoupon(c, errMsg) {
    if (!c) { setCoupon(null); if (errMsg) showToast(errMsg); return }
    setCoupon(c)
    showToast(`Coupon "${c}" applied!`)
  }

  function reorder(restId) {
    const r = SA_RESTAURANTS.find((x) => x.id === restId) || SA_RESTAURANTS[0]
    addCardItem(r)
    setDrawerOpen(true)
  }

  function placeOrder() {
    const first = Object.values(cart)[0]
    if (!first) return
    const id = `#FP-${Math.floor(9100 + Math.random() * 800)}`
    const otp = String(Math.floor(1000 + Math.random() * 8999))
    const paid = Object.values(cart).reduce((s, x) => s + x.price * x.qty, 0)
    const live = {
      id, otp, eta: 14, progress: 72,
      title: `${first.restaurant} — ${first.name}`,
      restaurant: first.restaurant,
    }
    setLiveOrder(live)
    const restMatch = SA_RESTAURANTS.find((r) => r.name === first.restaurant)
    setOrders((o) => [{ id, restId: restMatch?.id || 'r1', restaurant: first.restaurant, item: first.name, total: paid, status: 'On the way', date: 'Just now', rating: 0 }, ...o])
    setCart({}); setCoupon(null); setTip(0)
    setDrawerOpen(false)
    setTab('home')
    showToast(`Order ${id} placed! Live tracker updated.`)
  }

  function resetAll() {
    setCategory('all'); setFilter('all'); setAiMode(null); setAiReason(''); setSearch('')
  }

  const menuRestaurant = menuFor ? SA_RESTAURANTS.find((r) => r.id === menuFor) : null

  return (
    <div className="superapp">
      <div className="sa-shell">
        <SARail tab={tab} onTab={goTab} wishlistCount={wishlist.size} ordersCount={orders.filter((o) => o.status !== 'Delivered').length} />

        <div className="sa-main">
          <SAHeader
            onExit={onExit}
            location={location}
            onLocation={(l) => { setLocation(l); showToast(`Location switched to ${l}`) }}
            search={search}
            onSearch={setSearch}
            searchHits={searchHits}
            onPickHit={(r) => { setMenuFor(r.id); setSearch('') }}
            cartCount={cartCount}
            cartSubtotal={cartSubtotal}
            onAI={focusAI}
            onCart={() => setDrawerOpen(true)}
          />

          <main className="sa-content">
            {tab === 'home' && (
              <HomeFeed
                liveOrder={liveOrder}
                onDismissLive={() => { setLiveOrder(null); showToast('Live tracker minimized — open My Orders anytime.') }}
                onOpenTracker={() => setTrackerOpen(true)}
                aiMode={aiMode}
                aiReason={aiReason}
                onAiMode={setAiModeMode}
                onAiReset={() => { setAiMode(null); setAiReason('') }}
                onAiSubmit={aiSubmit}
                onSearch={setSearch}
                category={category}
                onCategory={setCategory}
                filter={filter}
                onFilter={setFilter}
                search={search}
                list={list}
                cart={cart}
                wishlist={wishlist}
                onAdd={addCardItem}
                onQty={(id, d) => changeQty(id, d)}
                onToggleWish={toggleWish}
                onOpenMenu={setMenuFor}
                onCopy={(code) => {
                  navigator.clipboard?.writeText(code).catch(() => {})
                  showToast(`Coupon "${code}" copied to clipboard!`)
                }}
                onReset={resetAll}
              />
            )}

            {tab === 'orders' && (
              <OrdersTab
                orders={orders}
                onRate={(idx, stars) => {
                  setOrders((o) => o.map((x, i) => i === idx ? { ...x, rating: stars } : x))
                  showToast(`Thanks for rating ${stars}★!`)
                }}
                onReorder={reorder}
              />
            )}

            {tab === 'planner' && (
              <PlannerTab
                planIdx={plannerIdx}
                onRegenerate={() => { setPlannerIdx((i) => i + 1); showToast('AI regenerated your daily meal plan!') }}
                onAdd={(m) => {
                  addToCart({ id: `pl${plannerIdx}-${m.slot}`, name: m.name, restaurant: 'AI Meal Plan', price: m.cost, isVeg: true })
                  setDrawerOpen(true)
                }}
              />
            )}

            {tab === 'saved' && (
              <SavedTab
                saved={saved}
                onOpen={setMenuFor}
                onToggleWish={toggleWish}
              />
            )}

            {tab === 'insights' && <InsightsTab ordersCount={orders.length + 21} />}
          </main>
        </div>
      </div>

      <SAMobileNav tab={tab} onTab={goTab} />

      <SACartDrawer
        open={drawerOpen}
        cart={cart}
        coupon={coupon}
        tip={tip}
        onClose={() => setDrawerOpen(false)}
        onQty={changeQty}
        onApplyCoupon={applyCoupon}
        onSetTip={setTip}
        onAddUpsell={addUpsell}
        onPlaceOrder={placeOrder}
      />
      <MenuModal
        restaurant={menuRestaurant}
        onClose={() => setMenuFor(null)}
        onAdd={(m) => {
          const r = menuRestaurant
          addToCart({ id: m.id, name: m.name, restaurant: r.name, price: m.price, isVeg: m.isVeg })
        }}
      />
      <TrackerModal open={trackerOpen} order={liveOrder} onClose={() => setTrackerOpen(false)} onToast={showToast} />
      <SAToast toast={toast} />
    </div>
  )
}
