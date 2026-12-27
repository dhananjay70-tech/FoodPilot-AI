import DishImage from '../ui/DishImage'
import Icon from '../ui/Icon'
import { CUISINE_PHOTO } from '../../lib/dishImages'
import { useCuisines } from './catalog'

// The cuisines the restaurants actually serve. Picking one filters the
// restaurants and dishes below.
export default function CategoryCarousel({ active, onSelect }) {
  const cuisines = useCuisines()
  const categories = [{ id: 'all', name: 'All' }, ...cuisines.map((c) => ({ id: c, name: c }))]

  return (
    <section className="lx-section" aria-labelledby="lx-cats-title">
      <div className="lx-head">
        <h2 id="lx-cats-title">What's on your mind?</h2>
      </div>
      <div className="lx-cats">
        {categories.map((cat) => (
          <button
            key={cat.id}
            type="button"
            className="lx-cat"
            aria-pressed={active === cat.id}
            onClick={() => onSelect(cat.id)}
          >
            <span className="lx-cat-art">
              {cat.id === 'all'
                ? <Icon name="utensilsCrossed" size={30} />
                : <DishImage name={CUISINE_PHOTO[cat.id] || cat.id} sizes="96px" alt="" />}
            </span>
            <span>{cat.name}</span>
          </button>
        ))}
      </div>
    </section>
  )
}
