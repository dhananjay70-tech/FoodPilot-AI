import { useCallback, useEffect, useRef, useState } from 'react'
import LandingNavbar from '../components/landing/LandingNavbar'
import Hero from '../components/landing/Hero'
import CategoryCarousel from '../components/landing/CategoryCarousel'
import OffersSection from '../components/landing/OffersSection'
import MealGrid from '../components/landing/MealGrid'
import AiComboSection from '../components/landing/AiComboSection'
import AppBanner from '../components/landing/AppBanner'
import LandingFooter from '../components/landing/LandingFooter'
import CartDrawer from '../components/landing/CartDrawer'
import TrackingModal from '../components/landing/TrackingModal'
import Toast from '../components/landing/Toast'
import { DISHES, LOCATIONS } from '../data/mockMenu'

// pf4 landing page — Swiggy/Zomato-style marketplace surface shown to
// signed-out visitors. Cart/search/filters are local demo state backed by
// mockMenu.js; real catalog + auth take over after sign-in.
export default function LandingView({ onSignIn }) {
  const [location, setLocation] = useState(LOCATIONS[0])
  const [search, setSearch] = useState('')
  const [category, setCategory] = useState('all')
  const [filter, setFilter] = useState('all')
  const [cart, setCart] = useState({})
  const [drawerOpen, setDrawerOpen] = useState(false)
  const [tracking, setTracking] = useState(false)
  const [orderId, setOrderId] = useState(0)
  const [toast, setToast] = useState('')
  const toastTimer = useRef(null)
  const menuRef = useRef(null)

  const showToast = useCallback((msg) => {
    setToast(msg)
    clearTimeout(toastTimer.current)
    toastTimer.current = setTimeout(() => setToast(''), 2600)
  }, [])

  useEffect(() => () => clearTimeout(toastTimer.current), [])

  const cartCount = Object.values(cart).reduce((s, q) => s + q, 0)

  function scrollToMenu() {
    menuRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  function handleSearch(q) {
    setSearch(q)
    scrollToMenu()
    if (q) showToast(`AI matched dishes for "${q}"`)
  }

  function handleCategory(catId) {
    setCategory(catId)
    scrollToMenu()
  }

  function addToCart(id) {
    setCart((c) => ({ ...c, [id]: (c[id] || 0) + 1 }))
    const d = DISHES.find((x) => x.id === id)
    if (d) showToast(`Added ${d.name} to cart`)
  }

  function changeQty(id, delta) {
    setCart((c) => {
      const next = { ...c }
      next[id] = (next[id] || 0) + delta
      if (next[id] <= 0) delete next[id]
      return next
    })
  }

  function copyCoupon(code) {
    navigator.clipboard?.writeText(code).catch(() => {})
    showToast(`Coupon "${code}" copied! Apply it in your cart.`)
  }

  function placeOrder() {
    setOrderId(Math.floor(1000 + Math.random() * 9000))
    setDrawerOpen(false)
    setTracking(true)
  }

  function resetAll() {
    setCategory('all')
    setFilter('all')
    setSearch('')
  }

  return (
    <div className="landing" id="lp-top">
      <LandingNavbar
        location={location}
        onLocation={(l) => { setLocation(l); showToast(`Location updated to ${l}`) }}
        search={search}
        onSearch={(q) => { setSearch(q); if (q) scrollToMenu() }}
        cartCount={cartCount}
        onSignIn={onSignIn}
        onOpenCart={() => setDrawerOpen(true)}
      />

      <main>
        <Hero location={location} onSearch={handleSearch} />
        <CategoryCarousel active={category} onSelect={handleCategory} onViewAll={() => { setCategory('all'); scrollToMenu() }} />
        <OffersSection onCopy={copyCoupon} />
        <div ref={menuRef}>
          <MealGrid
            category={category}
            onCategory={setCategory}
            filter={filter}
            onFilter={setFilter}
            search={search}
            cart={cart}
            onAdd={addToCart}
            onQty={changeQty}
            onReset={resetAll}
          />
        </div>
        <AiComboSection
          onAddCombo={(id) => {
            changeQty(id, 1)
            setDrawerOpen(true)
            showToast('Combo added to cart')
          }}
        />
        <AppBanner onToast={showToast} />
      </main>

      <LandingFooter />

      <CartDrawer
        open={drawerOpen}
        cart={cart}
        onClose={() => setDrawerOpen(false)}
        onQty={changeQty}
        onClear={() => setCart({})}
        onPlaceOrder={placeOrder}
        onToast={showToast}
      />
      <TrackingModal open={tracking} orderId={orderId} onClose={() => setTracking(false)} />
      <Toast toast={toast} />
    </div>
  )
}
