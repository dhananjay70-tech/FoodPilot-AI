import { useEffect, useState } from 'react'
import { getRestaurant } from '../services/catalogService'
import RestaurantCard from '../components/restaurant/RestaurantCard'
import DishCard from '../components/restaurant/DishCard'
import { useFavorites } from '../context/FavoritesContext'

export default function FavoritesView({ onViewMenu, onNavigate }) {
  const { favorites, loading, error, refresh } = useFavorites()
  const { restaurants, dishes } = favorites
  const empty = !restaurants.length && !dishes.length

  useEffect(() => { refresh() }, [refresh])

  const [openError, setOpenError] = useState('')
  async function openDish(dish) {
    setOpenError('')
    try {
      onViewMenu({ ...(await getRestaurant(dish.restaurant_id)), focusDish: dish.name })
    } catch (e) {
      setOpenError(e.message)
    }
  }

  return (
    <div className="account-view">
      <header className="view-header">
        <h1>Favorites</h1>
        <p className="muted">Restaurants and dishes you saved.</p>
      </header>

      {error && <div className="panel-error">{error} <button className="link-btn" onClick={refresh}>Try again</button></div>}
      {loading && empty && <div className="muted">Loading favorites…</div>}
      {!loading && !error && empty && (
        <div className="cart-empty">
          <p className="muted">Nothing saved yet. Tap the heart on a restaurant or dish.</p>
          <button className="btn-primary" onClick={() => onNavigate('restaurants')}>Browse restaurants</button>
        </div>
      )}

      {restaurants.length > 0 && (
        <section className="account-section">
          <h2>Restaurants</h2>
          <div className="rest-grid">
            {restaurants.map((r) => <RestaurantCard key={r.id} restaurant={r} onViewMenu={onViewMenu} />)}
          </div>
        </section>
      )}
      {dishes.length > 0 && (
        <section className="account-section">
          <h2>Dishes</h2>
          {openError && <div className="panel-error">{openError}</div>}
          <div className="dish-grid">
            {dishes.map((d) => (
              <div key={d.id} className="fav-dish">
                <DishCard dish={d} restaurantName={d.restaurant_name} photo />
                <button className="link-btn" onClick={() => openDish(d)}>View at {d.restaurant_name}</button>
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  )
}
