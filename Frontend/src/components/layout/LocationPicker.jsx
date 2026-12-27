import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import Icon from '../ui/Icon'
import { useLocation } from '../../context/LocationContext'
import { useCities, useCitySuggestions } from '../../hooks/useCities'

const count = (n) => `${n} restaurant${n === 1 ? '' : 's'}`

// Delivery-location picker. Every location offered is a city from the
// restaurant records. Rendered through a portal to <body> because
// .app-header uses backdrop-filter, which would clip a fixed child.
export default function LocationPicker({ open, onClose }) {
  // mounted only while open, so each opening starts clean
  return open ? createPortal(<PickerDialog onClose={onClose} />, document.body) : null
}

function PickerDialog({ onClose }) {
  const { apply, location: current } = useLocation()
  const { cities, loading, error, reload } = useCities()
  const [query, setQuery] = useState('')
  const [pending, setPending] = useState('') // city waiting for "Confirm location"
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState('')

  useEffect(() => {
    const onKey = (e) => { if (e.key === 'Escape') onClose() }
    document.addEventListener('keydown', onKey)
    const overflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      document.removeEventListener('keydown', onKey)
      document.body.style.overflow = overflow
    }
  }, [onClose])

  const suggestions = useCitySuggestions(query)
  const searched = query.trim() !== ''
  const shown = searched ? suggestions.matches : cities // all cities until a search
  const selected = cities.find((c) => c.city === pending)

  function choose(city) {
    setPending(city)
    setSaveError('')
  }

  async function confirm() {
    setSaving(true); setSaveError('')
    try {
      await apply(pending)
      onClose()
    } catch (e) {
      setSaveError(e.message)
      setSaving(false)
    }
  }

  return (
    <div className="loc-backdrop" onClick={onClose}>
      <div className="loc-modal" role="dialog" aria-modal="true" aria-label="Choose delivery location" onClick={(e) => e.stopPropagation()}>
        <div className="loc-scroll">
          <div className="loc-head">
            <div className="loc-head-text">
              <span className="loc-head-icon"><Icon name="mapPin" size={18} /></span>
              <div>
                <h3>Choose your delivery location</h3>
                <p>Find restaurants and food available near you</p>
              </div>
            </div>
            <button className="loc-close" onClick={onClose} aria-label="Close location picker">
              <Icon name="x" size={16} />
            </button>
          </div>

          <div className="loc-search-box">
            <Icon name="search" size={15} />
            <input
              type="text"
              placeholder="Search city…"
              aria-label="Search city"
              maxLength={200}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>

          {loading && <p className="loc-hint" role="status">Loading locations…</p>}
          {error && (
            <div className="loc-gps-fail" role="alert">
              <p className="loc-error">{error}</p>
              <button type="button" className="loc-retry" onClick={reload}>Retry</button>
            </div>
          )}
          {!loading && !error && cities.length === 0 && <p className="loc-empty">No delivery locations are available yet.</p>}
          {suggestions.searching && <p className="loc-hint" role="status">Searching…</p>}
          {suggestions.error && (
            <div className="loc-gps-fail" role="alert">
              <p className="loc-error">{suggestions.error}</p>
              <button type="button" className="loc-retry" onClick={suggestions.retry}>Retry</button>
            </div>
          )}

          <ul className="loc-suggest">
            {shown.map((c) => (
              <li key={c.city}>
                <button
                  type="button"
                  className={pending === c.city ? 'is-selected' : ''}
                  aria-pressed={pending === c.city}
                  onClick={() => choose(c.city)}
                >
                  <Icon name="mapPin" size={14} />
                  <span>
                    <strong>{c.city}</strong>
                    <small>{count(c.restaurant_count)} · {c.open_count} open</small>
                  </span>
                  {current.city === c.city && <em className="loc-current">Current</em>}
                </button>
              </li>
            ))}
            {searched && !suggestions.searching && !suggestions.error && shown.length === 0 && (
              <li className="loc-empty">
                No match for “{query.trim()}”. Our restaurants are listed by city only, so try a city name.
              </li>
            )}
          </ul>

          {pending && (
            <div className="loc-preview" role="status">
              <Icon name="checkCircle" size={16} />
              <div>
                <strong>{pending}</strong>
                {selected && <small>{count(selected.restaurant_count)} available</small>}
              </div>
            </div>
          )}
          {saveError && <p className="loc-error" role="alert">{saveError}</p>}

          <button className="loc-confirm" onClick={confirm} disabled={!pending || saving}>
            {saving ? 'Saving…' : 'Confirm location'}
          </button>
        </div>
      </div>
    </div>
  )
}
