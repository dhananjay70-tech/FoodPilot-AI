import { CATEGORIES } from '../../data/mockMenu'

// "What's on your mind?" — horizontal circular category carousel.
// Clicking a category filters the meal grid below.
export default function CategoryCarousel({ active, onSelect, onViewAll }) {
  return (
    <section className="lp-section lp-cats">
      <div className="lp-section-head">
        <h2>What's on your mind?</h2>
        <button className="lp-link-btn" onClick={onViewAll}>View All</button>
      </div>
      <div className="lp-cat-carousel">
        {CATEGORIES.map((cat) => {
          const isActive = active === cat.id
          return (
            <button
              key={cat.id}
              className={`lp-cat ${isActive ? 'active' : ''}`}
              onClick={() => onSelect(cat.id)}
            >
              <span className="lp-cat-img">
                <img src={cat.img} alt={cat.name} loading="lazy" />
              </span>
              <span className="lp-cat-name">{cat.name}</span>
            </button>
          )
        })}
      </div>
    </section>
  )
}
