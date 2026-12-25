import { useCallback, useEffect, useState } from 'react'
import { listRestaurants, listRestaurantDishes, listDishes, getRestaurant } from '../services/catalogService'
import RestaurantCard from '../components/restaurant/RestaurantCard'
import DishCard from '../components/restaurant/DishCard'
import Icon from '../components/ui/Icon'

const inr = (v) => `₹${Number(v ?? 0).toFixed(2).replace(/\.00$/, '')}`

// Explore view: restaurant browsing + dish search. All data from the
// public catalog APIs; "Add" writes to the real cart via CartContext.
// `exploreFocus` ({tab?, restaurant?}) lets other views deep-link here —
// e.g. the dashboard's "View Menu" passes a restaurant source_id.
export default function ExploreView({ exploreFocus, onFocusHandled }) {
  const [tab, setTab] = useState('restaurants')
  const [q, setQ] = useState('')
  const [city, setCity] = useState('')
  const [cuisine, setCuisine] = useState('')
  const [restaurants, setRestaurants] = useState([])
  const [dishes, setDishes] = useState([])
  const [menuFor, setMenuFor] = useState(null) // {restaurant, dishes}
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const loadRestaurants = useCallback(async () => {
    setLoading(true); setError('')
    try {
      const data = await listRestaurants({ q, city, cuisine, limit: 24 })
      setRestaurants(data.items || [])
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }, [q, city, cuisine])

  const loadDishes = useCallback(async () => {
    setLoading(true); setError('')
    try {
      const data = await listDishes({ q, limit: 48 })
      setDishes(data.items || [])
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }, [q])

  useEffect(() => {
    const t = setTimeout(() => {
      if (tab === 'restaurants') loadRestaurants()
      else loadDishes()
    }, 250)
    return () => clearTimeout(t)
  }, [tab, loadRestaurants, loadDishes])

  async function openMenu(r) {
    setLoading(true); setError('')
    try {
      const data = await listRestaurantDishes(r.id, { limit: 100 })
      setMenuFor({ restaurant: r, dishes: data.items || data || [] })
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  // Deep-link: open a specific restaurant's menu or a tab from elsewhere.
  useEffect(() => {
    if (!exploreFocus) return
    if (exploreFocus.tab) setTab(exploreFocus.tab)
    if (exploreFocus.q !== undefined) setQ(exploreFocus.q)
    if (exploreFocus.cuisine !== undefined) {
      setCuisine(exploreFocus.cuisine)
      setTab('restaurants')
    }
    if (exploreFocus.restaurant) {
      ;(async () => {
        setLoading(true); setError('')
        try {
          const r = await getRestaurant(exploreFocus.restaurant)
          const data = await listRestaurantDishes(r.id, { limit: 100 })
          setTab('restaurants')
          setMenuFor({ restaurant: r, dishes: data.items || data || [] })
        } catch (e) {
          setError(e.message)
        } finally {
          setLoading(false)
          onFocusHandled?.()
        }
      })()
    } else {
      onFocusHandled?.()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [exploreFocus])

  return (
    <div className="explore-view">
      <header className="view-header">
        <h1>Explore</h1>
        <p className="muted">Browse restaurants and dishes — prices and availability are live.</p>
      </header>

      <div className="explore-controls">
        <div className="tabs" role="tablist">
          <button role="tab" aria-selected={tab === 'restaurants'} className={tab === 'restaurants' ? 'active' : ''} onClick={() => { setTab('restaurants'); setMenuFor(null) }}>Restaurants</button>
          <button role="tab" aria-selected={tab === 'dishes'} className={tab === 'dishes' ? 'active' : ''} onClick={() => { setTab('dishes'); setMenuFor(null) }}>Dishes</button>
        </div>
        <input
          className="search-input"
          placeholder={tab === 'restaurants' ? 'Search restaurants, city or cuisine…' : 'Search dishes…'}
          value={q}
          onChange={(e) => setQ(e.target.value)}
          aria-label="Search"
        />
        {tab === 'restaurants' && (
          <input
            className="search-input search-input-small"
            placeholder="City"
            value={city}
            onChange={(e) => setCity(e.target.value)}
            aria-label="Filter by city"
          />
        )}
        {tab === 'restaurants' && cuisine && (
          <button className="cuisine-chip" onClick={() => setCuisine('')} aria-label="Clear cuisine filter">
            {cuisine} <Icon name="x" size={12} />
          </button>
        )}
      </div>

      {error && <div className="panel-error">{error}</div>}
      {loading && <div className="muted">Loading…</div>}

      {menuFor ? (
        <section>
          <button className="link-btn" onClick={() => setMenuFor(null)}>← Back to restaurants</button>
          <h2 className="menu-title">{menuFor.restaurant.name} <span className="muted">{menuFor.restaurant.cuisine} · {menuFor.restaurant.city}</span></h2>
          <div className="dish-list">
            {menuFor.dishes.map((d) => (
              <DishCard key={d.id} dish={d} restaurantName={menuFor.restaurant.name} />
            ))}
            {menuFor.dishes.length === 0 && <p className="muted">No dishes found.</p>}
          </div>
        </section>
      ) : tab === 'restaurants' ? (
        <div className="rest-grid">
          {restaurants.map((r) => (
            <RestaurantCard key={r.id} restaurant={r} onViewMenu={openMenu} />
          ))}
          {!loading && restaurants.length === 0 && <p className="muted">No restaurants match.</p>}
        </div>
      ) : (
        <div className="dish-list">
          {dishes.map((d) => (
            <DishCard key={d.id} dish={d} />
          ))}
          {!loading && dishes.length === 0 && <p className="muted">No dishes match.</p>}
        </div>
      )}
    </div>
  )
}
