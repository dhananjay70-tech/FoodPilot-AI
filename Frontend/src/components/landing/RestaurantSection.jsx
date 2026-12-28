import { useState } from 'react'
import DishImage from '../ui/DishImage'
import Icon from '../ui/Icon'
import { restaurantCover } from '../../lib/dishImages'
import { useCities, useTopRestaurants } from './catalog'

function RestaurantTile({ restaurant: r, onOpen }) {
  return (
    <article className="lx-card">
      <DishImage
        {...restaurantCover(r)}
        cuisine={r.cuisine}
        sizes="(max-width: 600px) 92vw, 300px"
        alt={`${r.cuisine} cuisine (illustrative photo)`}
      />
      <div className="lx-card-body">
        <div className="lx-card-title">
          <h3>{r.name}</h3>
          {r.rating != null && (
            <span className="lx-rating"><Icon name="star" size={11} /> {Number(r.rating).toFixed(1)}</span>
          )}
        </div>
        <p className="lx-meta">{r.cuisine} · {r.city}</p>
        <div className="lx-card-foot">
          <span className={`lx-status ${r.is_open ? 'open' : 'closed'}`}>{r.is_open ? 'Open' : 'Closed'}</span>
          <button type="button" className="lx-btn lx-btn-line" onClick={() => onOpen(r)} aria-label={`View the menu of ${r.name}`}>
            View menu
          </button>
        </div>
      </div>
    </article>
  )
}

// Best rated restaurants that are open, straight from the database.
export default function RestaurantSection({ cuisine, onOpen }) {
  const [city, setCity] = useState('')
  const cities = useCities()
  const { data, error } = useTopRestaurants({ city, cuisine })

  return (
    <section id="lp-restaurants" className="lx-band" aria-labelledby="lx-rest-title">
      <div className="lx-head">
        <div>
          <h2 id="lx-rest-title">Popular restaurants</h2>
          <p>Top rated and open{cuisine ? ` · ${cuisine}` : ''}. Sign in to see a menu and order.</p>
        </div>
        <label className="lx-select">
          City
          <select value={city} onChange={(e) => setCity(e.target.value)}>
            <option value="">All cities</option>
            {cities.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </label>
      </div>

      {error ? (
        <p className="lx-empty" role="alert">Restaurants could not be loaded. {error}</p>
      ) : data && !data.items.length ? (
        <p className="lx-empty">No open restaurant matches that choice.</p>
      ) : (
        <div className="lx-grid lx-grid-4">
          {data
            ? data.items.map((r) => <RestaurantTile key={r.id} restaurant={r} onOpen={onOpen} />)
            : Array.from({ length: 4 }, (_, i) => <div key={i} className="lx-card lx-skeleton" />)}
        </div>
      )}
    </section>
  )
}
