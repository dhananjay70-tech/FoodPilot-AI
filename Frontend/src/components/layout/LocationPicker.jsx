import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import Icon from '../ui/Icon'
import { useLocation } from '../../context/LocationContext'
import { useCities } from '../../hooks/useCities'

const count = (n) => `${n} restaurant${n === 1 ? '' : 's'}`

// Delivery-location picker. Every location offered is a city from the
// restaurant records. Rendered through a portal to <body> because
// .app-header uses backdrop-filter, which would clip a fixed child.
export default function LocationPicker({ open, onClose }) {
  // mounted only while open, so each opening starts clean
  return open ? createPortal(<PickerDialog onClose={onClose} />, document.body) : null
}

function PickerDialog({ onClose }) {
  const { apply, location: current, gps, detect, resetGps } = useLocation()
  const { cities, loading, error, reload } = useCities()
  const [mode, setMode] = useState('search') // search | manual
  const [query, setQuery] = useState('')
  const [pending, setPending] = useState(null) // {city, lat, lon, source, distance_km}
  const [outside, setOutside] = useState(null) // detected, but no restaurants there
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState('')
  const choice = useRef(0) // a later choice outranks a slow position fix

  useEffect(() => {
    resetGps()
    const onKey = (e) => { if (e.key === 'Escape') onClose() }
    document.addEventListener('keydown', onKey)
    const overflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      choice.current++
      document.removeEventListener('keydown', onKey)
      document.body.style.overflow = overflow
    }
  }, [onClose, resetGps])

  const term = query.trim().toLowerCase()
  const matches = term ? cities.filter((c) => c.city.toLowerCase().includes(term)) : []
  const selected = pending && cities.find((c) => c.city === pending.city)
  const detecting = gps.status === 'detecting'

  function choose(next) {
    choice.current++
    setPending(next)
    setOutside(null)
    setSaveError('')
  }

  async function runGps() {
    choose(null)
    const mine = choice.current
    const found = await detect()
    if (!found || mine !== choice.current) return
    if (found.supported) setPending({ ...found, source: 'gps' })
    else setOutside(found)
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

  const cityOption = (c) => (
    <li key={c.city}>
      <button
        type="button"
        className={pending?.city === c.city ? 'is-selected' : ''}
        aria-pressed={pending?.city === c.city}
        onClick={() => choose({ city: c.city, source: 'manual' })}
      >
        <Icon name="mapPin" size={14} />
        <span>
          <strong>{c.city}</strong>
          <small>{count(c.restaurant_count)} · {c.open_count} open</small>
        </span>
        {current.city === c.city && <em className="loc-current">Current</em>}
      </button>
    </li>
  )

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

          <button className={`loc-gps-card${detecting ? ' is-detecting' : ''}`} onClick={runGps} disabled={detecting}>
            <span className="loc-gps-icon">
              {detecting ? <span className="loc-spinner light" /> : <Icon name="navigation" size={20} />}
            </span>
            <span className="loc-gps-text">
              <strong>Detect my current location</strong>
              <small>Your browser will ask for permission first.</small>
            </span>
            <span className="loc-gps-action">{detecting ? 'Detecting…' : 'Use current location'}</span>
          </button>
          {detecting && <p className="loc-hint" role="status">Waiting for your browser to share the location…</p>}
          {gps.error && (
            <div className="loc-gps-fail" role="alert">
              <p className="loc-error">{gps.error}</p>
              <button className="loc-retry" onClick={runGps}>Retry</button>
            </div>
          )}
          {outside && (
            <p className="loc-outside" role="status">
              We found you at {outside.lat.toFixed(3)}, {outside.lon.toFixed(3)}, but we have no restaurants there.
              The nearest are in {outside.city}, about {Math.round(outside.distance_km)} km away. Choose a city below.
            </p>
          )}

          <div className="loc-divider"><span>OR</span></div>

          {loading && <p className="loc-hint" role="status">Loading locations…</p>}
          {error && (
            <div className="loc-gps-fail" role="alert">
              <p className="loc-error">{error}</p>
              <button className="loc-retry" onClick={reload}>Retry</button>
            </div>
          )}
          {!loading && !error && cities.length === 0 && <p className="loc-empty">No delivery locations are available yet.</p>}

          {mode === 'search' ? (
            <>
              <div className="loc-search-box">
                <Icon name="search" size={15} />
                <input
                  type="text"
                  placeholder="Search city, locality or address…"
                  aria-label="Search city, locality or address"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                />
              </div>
              <ul className="loc-suggest">
                {matches.map(cityOption)}
                {term && !loading && !error && matches.length === 0 && (
                  <li className="loc-empty">
                    No match for “{query.trim()}”. Our restaurants are listed by city only, not by locality or street address.
                  </li>
                )}
              </ul>
              <button className="loc-manual-link" onClick={() => setMode('manual')}>
                <Icon name="edit" size={14} /> Enter location manually
              </button>
            </>
          ) : (
            <>
              <button type="button" className="loc-back-link" onClick={() => setMode('search')}>
                <Icon name="arrowLeft" size={14} /> Back to search
              </button>
              <p className="loc-hint">Choose one of the cities we serve.</p>
              <ul className="loc-suggest">{cities.map(cityOption)}</ul>
            </>
          )}

          {pending && (
            <div className="loc-preview" role="status">
              <Icon name="checkCircle" size={16} />
              <div>
                <strong>{pending.city}</strong>
                {selected && <small>{count(selected.restaurant_count)} available</small>}
                {pending.source === 'gps' && (
                  <small className="loc-src">Detected: nearest restaurant is {pending.distance_km} km away</small>
                )}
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
