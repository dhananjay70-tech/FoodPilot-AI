import { useState } from 'react'
import { AuthProvider, useAuth } from './context/AuthContext'
import { CartProvider, useCart } from './context/CartContext'
import AuthScreen from './components/auth/AuthScreen'
import LandingView from './views/LandingView'
import AppSidebar from './components/layout/AppSidebar'
import AppHeader from './components/layout/AppHeader'
import DashboardView from './views/DashboardView'
import AgentView from './views/AgentView'
import ExploreView from './views/ExploreView'
import OrdersView from './views/OrdersView'
import CartView from './views/CartView'
import ProfileView from './views/ProfileView'
import SuperAppView from './views/SuperAppView'

const VIEWS = {
  dashboard: DashboardView,
  restaurants: ExploreView,
  explore: ExploreView,
  orders: OrdersView,
  cart: CartView,
  agent: AgentView,
  superapp: SuperAppView,
  profile: ProfileView,
  settings: ProfileView,
}

// Nav id -> explore deep-link intent (restaurants tab vs dishes tab)
const EXPLORE_FOCUS = {
  restaurants: { tab: 'restaurants' },
  explore: { tab: 'dishes' },
}

function Shell() {
  const { user, token, signIn, logout } = useAuth()
  const { cart } = useCart()
  const [view, setView] = useState('dashboard')
  const [agentIntent, setAgentIntent] = useState(null)
  const [exploreFocus, setExploreFocus] = useState(null)
  const [showAuth, setShowAuth] = useState(false)
  const [sideOpen, setSideOpen] = useState(false)

  if (!token) {
    // pf4: signed-out visitors get the Swiggy/Zomato-style landing page;
    // "Sign In" swaps to the real auth screen.
    if (!showAuth) return <LandingView onSignIn={() => setShowAuth(true)} />
    return <AuthScreen onSignIn={signIn} onBack={() => setShowAuth(false)} />
  }
  if (!user) {
    return <div className="auth-screen"><div className="muted">Signing you in…</div></div>
  }

  const View = VIEWS[view] || DashboardView
  const immersive = view === 'superapp'

  function navigate(next, focus) {
    setExploreFocus(focus !== undefined ? focus : (EXPLORE_FOCUS[next] || null))
    setView(next)
    setSideOpen(false)
  }

  function askAgent(text) {
    setAgentIntent({ type: 'send', text })
    setView('agent')
  }

  function viewRestaurantMenu(restaurant) {
    setExploreFocus({ tab: 'restaurants', restaurant: restaurant.source_id || restaurant.id })
    setView('restaurants')
  }

  function exploreCategory(cuisine) {
    navigate('explore', { tab: 'restaurants', cuisine })
  }

  function globalSearch(term) {
    setExploreFocus({ tab: 'dishes', q: term })
    setView('explore')
  }

  function checkoutFromCart() {
    setAgentIntent({ type: 'send', text: 'Please preview my order so I can confirm checkout.' })
    setView('agent')
  }

  const viewProps = {
    dashboard: {
      onNavigate: navigate,
      onAskAgent: askAgent,
      onViewMenu: viewRestaurantMenu,
      onViewOrders: () => navigate('orders'),
      onExploreCategory: exploreCategory,
    },
    agent: { agentIntent, onIntentHandled: () => setAgentIntent(null) },
    cart: { onCheckout: checkoutFromCart },
    restaurants: { exploreFocus, onFocusHandled: () => setExploreFocus(null) },
    explore: { exploreFocus, onFocusHandled: () => setExploreFocus(null) },
  }[view] || {}

  if (immersive) {
    return (
      <div className="app-shell app-shell--immersive">
        <main className="app-main">
          <View key={view} {...viewProps} />
        </main>
      </div>
    )
  }

  return (
    <div className="app-shell">
      <AppSidebar
        view={view}
        onNavigate={navigate}
        user={user}
        onLogout={logout}
        cartCount={cart.item_count || 0}
        open={sideOpen}
        onClose={() => setSideOpen(false)}
      />
      <div className="app-body">
        <AppHeader
          onMenu={() => setSideOpen(true)}
          user={user}
          onNavigate={navigate}
          onSearch={globalSearch}
          cartCount={cart.item_count || 0}
          cartTotal={cart.grand_total || 0}
        />
        <main className="app-main">
          <View key={view} {...viewProps} />
        </main>
      </div>
    </div>
  )
}

export default function App() {
  return (
    <AuthProvider>
      <CartProvider>
        <Shell />
      </CartProvider>
    </AuthProvider>
  )
}
