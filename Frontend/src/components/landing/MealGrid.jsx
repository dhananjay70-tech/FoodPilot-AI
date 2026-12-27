import DishImage from '../ui/DishImage'
import Icon from '../ui/Icon'
import { inr } from '../../lib/format'
import { useDishes } from './catalog'

const SHOWN = 8

// Each chip maps to something the menu data really records.
const FILTERS = [
  { id: 'all', label: 'All Dishes' },
  { id: 'budget', label: '💸 Under ₹199', query: { maxPrice: '199' } },
  { id: 'veg', label: '🟢 Veg Only', query: { vegType: 'veg' } },
  { id: 'spicy', label: '🌶️ Spicy', keep: (d) => d.spice_level >= 4 },
  { id: 'biryani', label: '🍛 Biryani', term: 'biryani' },
  { id: 'paneer', label: '🧀 Paneer', term: 'paneer' },
  { id: 'dosa', label: '🥞 Dosa', term: 'dosa' },
]

const VEG_LABEL = { veg: 'Vegetarian', egg: 'Contains egg', nonveg: 'Non-vegetarian' }

function MealCard({ dish, onAdd, onAgent }) {
  const closed = dish.restaurant_is_open === false
  return (
    <article className="lx-card">
      <div className="lx-card-media">
        <DishImage name={dish.name} sizes="(max-width: 600px) 92vw, 300px" />
        <span className="lx-badge">{dish.prep_minutes} min prep</span>
        {dish.rating != null && (
          <span className="lx-rating"><Icon name="star" size={11} /> {Number(dish.rating).toFixed(1)}</span>
        )}
      </div>
      <div className="lx-card-body">
        <div className="lx-card-title">
          <p className="lx-meta lx-rest">{dish.restaurant_name}</p>
          <span className={`lx-veg ${dish.veg_type}`} role="img" aria-label={VEG_LABEL[dish.veg_type]} title={VEG_LABEL[dish.veg_type]} />
        </div>
        <h3>{dish.name}</h3>
        <div className="lx-card-foot">
          <span className="lx-price">{inr(dish.price)}</span>
          <span className="lx-card-actions">
            <button
              type="button"
              className="lx-ask"
              onClick={() => onAgent(`Tell me about ${dish.name} from ${dish.restaurant_name}`)}
              aria-label={`Ask AI about ${dish.name}`}
              title="Ask AI"
            >
              <Icon name="sparkles" size={15} />
            </button>
            <button
              type="button"
              className="lx-btn lx-btn-primary"
              onClick={() => onAdd(dish)}
              disabled={closed}
              aria-label={closed ? `${dish.name}: restaurant closed` : `Add ${dish.name} to cart`}
            >
              {closed ? 'Closed' : '+ Add'}
            </button>
          </span>
        </div>
      </div>
    </article>
  )
}

// Live menu explorer: best rated dishes, narrowed by search and one chip.
export default function MealGrid({ search, query, onSearch, filter, onFilter, onAdd, onAgent, onReset }) {
  const chip = FILTERS.find((f) => f.id === filter) || FILTERS[0]
  const typed = query.trim()
  const { data, error } = useDishes({ q: typed || chip.term || '', ...chip.query })

  // one card per dish name, so eight different dishes are shown
  const seen = new Set()
  const list = (data?.items || [])
    .filter((d) => !chip.keep || chip.keep(d))
    .filter((d) => !typed || !chip.term || d.name.toLowerCase().includes(chip.term))
    .filter((d) => typed || chip.term || (!seen.has(d.name) && seen.add(d.name)))
    .slice(0, SHOWN)

  return (
    <section id="lp-menu" className="lx-band lx-explorer" aria-labelledby="lx-dish-title">
      <div className="lx-wrap lx-reveal">
        <div className="lx-head">
          <div>
            <p className="lx-tag"><Icon name="flame" size={13} /> Live Menu Explorer</p>
            <h2 id="lx-dish-title">Handpicked dishes</h2>
            <p>Filter by diet, taste or budget. Add to your cart or ask the AI Agent about a dish.</p>
          </div>
          <label className="lx-search">
            <Icon name="search" size={16} />
            <input
              type="search"
              placeholder="Search biryani, dosa, paneer…"
              value={search}
              onChange={(e) => onSearch(e.target.value)}
              aria-label="Search dishes"
            />
          </label>
        </div>

        <div className="lx-pills" role="group" aria-label="Dish filters">
          {FILTERS.map((f) => (
            <button key={f.id} type="button" aria-pressed={filter === f.id} onClick={() => onFilter(f.id)}>
              {f.label}
            </button>
          ))}
        </div>

        {error || (data && list.length === 0) ? (
          <div className="lx-empty">
            <h3>{error ? 'The menu could not be loaded' : 'No matching dishes found'}</h3>
            <p>{error || 'Try clearing your search or switching filters.'}</p>
            {!error && <button type="button" className="lx-btn lx-btn-primary" onClick={onReset}>Reset filters</button>}
          </div>
        ) : (
          <div className="lx-grid">
            {data
              ? list.map((d) => <MealCard key={d.id} dish={d} onAdd={onAdd} onAgent={onAgent} />)
              : Array.from({ length: 4 }, (_, i) => <div key={i} className="lx-card lx-skeleton" />)}
          </div>
        )}
        <p className="lx-note">
          Photos show the type of dish, not a particular restaurant's serving.{' '}
          <a href={`${import.meta.env.BASE_URL}images/CREDITS.md`} target="_blank" rel="noreferrer">Photo credits</a>
        </p>
      </div>
    </section>
  )
}
