import { useEffect, useState } from 'react'
import { addCartItem } from './services/cartService'
import { AuthProvider, useAuth } from './context/AuthContext'
import { CartProvider, useCart } from './context/CartContext'
import { AgentChatProvider, useAgentChatContext } from './context/AgentChatContext'
import { LocationProvider } from './context/LocationContext'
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
import RestaurantMenuView from './views/RestaurantMenuView'
import CheckoutView from './views/CheckoutView'
import FavoritesView from './views/FavoritesView'
import TrackingView from './views/TrackingView'
import AddressesView from './views/AddressesView'
import DietaryView from './views/DietaryView'
import HelpView from './views/HelpView'
import OffersView from './views/OffersView'
import SettingsView from './views/SettingsView'
import { FavoritesProvider } from './context/FavoritesContext'
import AgentOverlay from './components/agent/AgentOverlay'

const VIEWS = {
  dashboard: DashboardView,
  restaurants: ExploreView,
  explore: ExploreView,
  orders: OrdersView,
  cart: CartView,
  agent: AgentView,
  profile: ProfileView,
  settings: SettingsView,
  menu: RestaurantMenuView,
  checkout: CheckoutView,
  favorites: FavoritesView,
  tracking: TrackingView,
  addresses: AddressesView,
  dietary: DietaryView,
  help: HelpView,
  offers: OffersView,
}

// Nav id -> explore deep-link intent (restaurants tab vs dishes tab)
const EXPLORE_FOCUS = {
  restaurants: { tab: 'restaurants' },
  explore: { tab: 'dishes' },
}

function Shell() {
  const { user, token, signIn, logout } = useAuth()
  const { cart, refresh: refreshCart } = useCart()
  const chat = useAgentChatContext()
  const [view, setView] = useState('dashboard')
  const [agentIntent, setAgentIntent] = useState(null)
  const [exploreFocus, setExploreFocus] = useState(null)
  const [showAuth, setShowAuth] = useState(false)
  const [pending, setPending] = useState(null) // {view, agentText?, explore?}
  const [agentOverlay, setAgentOverlay] = useState(false)
  const [menuRestaurant, setMenuRestaurant] = useState(null)
  const [sideOpen, setSideOpen] = useState(false)
  const [notice, setNotice] = useState('')

  // pf6: logged-out CTAs (AI agent, restaurant menus) stash an intended
  // destination; after sign-in we navigate there once — agent prompts open
  // the full-screen workspace overlay on a fresh conversation.
  useEffect(() => {
    if (!pending || !user) return
    if (pending.view === 'agent') {
      chat.reset()
      if (pending.agentText) chat.send(pending.agentText)
      setAgentOverlay(true)
      setPending(null)
      return
    }
    // a dish picked on the landing page: add it now that there is an account
    if (pending.dish) {
      const { source_id: dishId, name } = pending.dish
      addCartItem(dishId, 1)
        .then(refreshCart)
        .catch((e) => setNotice(`${name} was not added to your cart: ${e.message}`))
    }
    if (pending.restaurant) setMenuRestaurant(pending.restaurant)
    if (pending.agentText) setAgentIntent({ type: 'send', text: pending.agentText })
    if (pending.explore) setExploreFocus(pending.explore)
    setView(pending.view)
    setPending(null)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pending, user])

<<<<<<< Updated upstream
  // a new session starts on the dashboard, not the page the last one ended on
  useEffect(() => {
    if (!token) setView('dashboard')
  }, [token])

=======
>>>>>>> Stashed changes
  function requestAuth(intent) {
    setPending(intent)
    setShowAuth(true)
  }

  if (!token) {
    // pf4/pf6: signed-out visitors get the landing page; CTAs that need an
    // account stash their destination and swap to the auth screen.
    if (!showAuth) {
      return (
        <LandingView
          onSignIn={() => setShowAuth(true)}
          onAgent={(text) => requestAuth({ view: 'agent', agentText: text || null })}
          onOpenRestaurant={(restaurant) => requestAuth({ view: 'menu', restaurant })}
          onAddDish={(dish) => requestAuth({ view: 'cart', dish })}
        />
      )
    }
    return <AuthScreen onSignIn={signIn} onBack={() => { setShowAuth(false); setPending(null) }} />
  }
  if (!user) {
    return <div className="auth-screen"><div className="muted">Signing you in…</div></div>
  }

  const View = VIEWS[view] || DashboardView

  function navigate(next, focus) {
    setNotice('')
    setExploreFocus(focus !== undefined ? focus : (EXPLORE_FOCUS[next] || null))
    setView(next)
    setSideOpen(false)
  }

  function askAgent(text) {
    setAgentIntent({ type: 'send', text })
    setView('agent')
  }

  function viewRestaurantMenu(restaurant) {
    setMenuRestaurant(restaurant)
    setView('menu')
    setSideOpen(false)
  }

  function exploreCategory(cuisine) {
    navigate('explore', { tab: 'restaurants', cuisine })
  }

  function globalSearch(term) {
    setExploreFocus({ tab: 'dishes', q: term })
    setView('explore')
  }

  function checkoutFromCart() {
    setView('checkout')
    setSideOpen(false)
  }

  const viewProps = {
    dashboard: {
      onNavigate: navigate,
      onAskAgent: askAgent,
      onViewMenu: viewRestaurantMenu,
      onViewOrders: () => navigate('orders'),
      onExploreCategory: exploreCategory,
    },
    agent: {
      agentIntent,
      onIntentHandled: () => setAgentIntent(null),
      onMenu: () => setSideOpen(true),
      onNavigate: navigate,
    },
    cart: { onCheckout: checkoutFromCart },
    orders: { onAskAgent: askAgent, onNavigate: navigate },
    favorites: { onViewMenu: viewRestaurantMenu, onNavigate: navigate },
    tracking: { onNavigate: navigate },
    profile: { onNavigate: navigate },
    settings: { onNavigate: navigate, onLogout: logout },
    help: { onAskAgent: askAgent, onNavigate: navigate },
    offers: { onNavigate: navigate },
    restaurants: { exploreFocus, onFocusHandled: () => setExploreFocus(null), onViewMenu: viewRestaurantMenu },
    explore: { exploreFocus, onFocusHandled: () => setExploreFocus(null), onViewMenu: viewRestaurantMenu },
    menu: {
      restaurant: menuRestaurant,
      onBack: () => navigate('explore'),
      onCheckout: checkoutFromCart,
    },
    checkout: {
      onTrackOrder: () => navigate('tracking'),
      onContinue: () => navigate('explore'),
    },
  }[view] || {}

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
        {/* the assistant has its own header */}
        {view !== 'agent' && (
          <AppHeader
            onMenu={() => setSideOpen(true)}
            user={user}
            onNavigate={navigate}
            onSearch={globalSearch}
            cartCount={cart.item_count || 0}
            cartTotal={cart.grand_total || 0}
          />
        )}
        <main className="app-main">
          {notice && <div className="panel-error" role="alert">{notice}</div>}
          <View key={view} {...viewProps} />
        </main>
      </div>
      <AgentOverlay open={agentOverlay} onClose={() => setAgentOverlay(false)} onNavigate={navigate} />
    </div>
  )
}

export default function App() {
  return (
    <AuthProvider>
      <CartProvider>
        <FavoritesProvider>
          <LocationProvider>
            <AgentChatProvider>
              <Shell />
            </AgentChatProvider>
          </LocationProvider>
        </FavoritesProvider>
      </CartProvider>
    </AuthProvider>
  )
}
