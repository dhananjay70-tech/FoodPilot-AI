import { useCallback, useEffect, useRef, useState } from 'react'
import { listRestaurants, listDishes, listCuisines, getRestaurant } from '../services/catalogService'
import RestaurantCard from '../components/restaurant/RestaurantCard'
import DishCard from '../components/restaurant/DishCard'
import CitySelect from '../components/ui/CitySelect'
import { useLocation } from '../context/LocationContext'

const inr = (v) => `₹${Number(v ?? 0).toFixed(2).replace(/\.00$/, '')}`

// Explore view: restaurant browsing + dish search. All data from the
// public catalog APIs; "Add" writes to the real cart via CartContext.
// `exploreFocus` ({tab?, restaurant?}) lets other views deep-link here —
// e.g. the dashboard's "View Menu" passes a restaurant source_id.
export default function ExploreView({ exploreFocus, onFocusHandled, onViewMenu }) {
  const { location } = useLocation()
  const [tab, setTab] = useState('restaurants')
  const [q, setQ] = useState('')
  const [city, setCity] = useState(location.city)
  const [cuisine, setCuisine] = useState('')
  const [restaurants, setRestaurants] = useState([])
  const [dishes, setDishes] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [total, setTotal] = useState(0)
  const [cuisines, setCuisines] = useState([])
  const latest = useRef(0) // only the newest request may update the list

  useEffect(() => { listCuisines().then(setCuisines).catch(() => {}) }, [])

  // offset 0 replaces the list; a later offset adds the next page to it
  const load = useCallback(async (offset = 0) => {
    const request = ++latest.current
    const byRestaurant = tab === 'restaurants'
    const setList = byRestaurant ? setRestaurants : setDishes
    setLoading(true); setError('')
    try {
      const data = byRestaurant
        ? await listRestaurants({ q, city, cuisine, limit: 24, offset })
        : await listDishes({ q, city, cuisine, sort: 'rating', limit: 48, offset })
      if (request !== latest.current) return
      setList((list) => (offset ? [...list, ...data.items] : data.items))
      setTotal(data.total)
    } catch (e) {
      if (request === latest.current) setError(e.message)
    } finally {
      if (request === latest.current) setLoading(false)
    }
  }, [tab, q, city, cuisine])

  // Follow the delivery location; "All cities" or another city can still be chosen.
  useEffect(() => { setCity(location.city) }, [location.city])

  useEffect(() => {
    const t = setTimeout(() => load(), 250)
    return () => clearTimeout(t)
  }, [load])

  function openMenu(r) {
    onViewMenu?.(r)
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
          setTab('restaurants')
          onViewMenu?.(r)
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
          <button role="tab" aria-selected={tab === 'restaurants'} className={tab === 'restaurants' ? 'active' : ''} onClick={() => setTab('restaurants')}>Restaurants</button>
          <button role="tab" aria-selected={tab === 'dishes'} className={tab === 'dishes' ? 'active' : ''} onClick={() => setTab('dishes')}>Dishes</button>
        </div>
        <input
          className="search-input"
          placeholder={tab === 'restaurants' ? 'Search restaurants, city or cuisine…' : 'Search dishes…'}
          value={q}
          onChange={(e) => setQ(e.target.value)}
          aria-label="Search"
        />
        <CitySelect
          className="search-input search-input-small"
          placeholder="All cities"
          value={city}
          onChange={setCity}
          aria-label="Filter by city"
        />
        <select className="search-input search-input-small" value={cuisine} onChange={(e) => setCuisine(e.target.value)} aria-label="Filter by cuisine">
          <option value="">All cuisines</option>
          {cuisines.map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
      </div>

      {error && <div className="panel-error">{error}</div>}
      {loading && <div className="muted">Loading…</div>}

      {tab === 'restaurants' ? (
        <div className="rest-grid">
          {restaurants.map((r) => (
            <RestaurantCard key={r.id} restaurant={r} onViewMenu={openMenu} />
          ))}
          {!loading && restaurants.length === 0 && <p className="muted">No restaurants match{city && ` in ${city}`}.</p>}
        </div>
      ) : (
        <div className="dish-grid">
          {dishes.map((d) => (
            <DishCard key={d.id} dish={d} photo />
          ))}
          {!loading && dishes.length === 0 && <p className="muted">No dishes match{city && ` in ${city}`}.</p>}
        </div>
      )}

      {(() => {
        const shown = tab === 'restaurants' ? restaurants.length : dishes.length
        if (!shown) return null
        return (
          <div className="list-more">
            <span className="muted">Showing {shown} of {total}</span>
            {shown < total && <button className="btn-ghost" disabled={loading} onClick={() => load(shown)}>Load more</button>}
          </div>
        )
      })()}

    </div>
  )
}
