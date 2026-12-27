import { useCallback, useEffect, useRef, useState } from 'react'
import TrackingMap from './TrackingMap'
import Icon from '../ui/Icon'
import { inr } from '../../lib/format'
import { getTracking, setDestination } from '../../services/trackingService'
import { currentStep, initials, minutesAway, nextPickup, routeSummary, TRACK_POLL_MS } from '../../lib/tracking'
import { DEMO_SECONDS, demoFrame, demoRoute, demoScene } from '../../lib/trackingDemo'

// the preview is a development tool unless a deployment switches it on
const DEMO_ALLOWED = import.meta.env.DEV || import.meta.env.VITE_TRACKING_DEMO === 'true'

const STEP_ICON = { placed: '🧾', confirmed: '👨‍🍳', preparing: '🍳', picked_up: '📦', on_the_way: '🛵', delivered: '🎉' }

const clock = (iso) => new Date(iso).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })

// The order's tracking, asked again every 10 seconds while the tab is visible.
function useTracking(orderId) {
  const [tracking, setTracking] = useState(null)
  const [error, setError] = useState('')
  // bumped by a save, so an older poll still in flight cannot undo it
  const version = useRef(0)
  const done = tracking?.status === 'delivered' || tracking?.status === 'cancelled'

  const load = useCallback(async (signal) => {
    const asked = version.current
    try {
      const data = await getTracking(orderId, { signal })
      if (asked !== version.current) return
      setTracking(data)
      setError('')
    } catch (e) {
      if (!signal?.aborted) setError(e.message)
    }
  }, [orderId])

  useEffect(() => {
    if (done) return undefined
    const abort = new AbortController()
    let timer
    let busy = false
    const tick = async () => {
      clearTimeout(timer)
      if (document.hidden || busy) return
      busy = true
      await load(abort.signal)
      busy = false
      // scheduled after the reply, so a slow server is never asked twice at once
      if (!abort.signal.aborted) timer = setTimeout(tick, TRACK_POLL_MS)
    }
    document.addEventListener('visibilitychange', tick)
    tick()
    return () => {
      abort.abort()
      clearTimeout(timer)
      document.removeEventListener('visibilitychange', tick)
    }
  }, [load, done])

  const replace = useCallback((data) => { version.current += 1; setTracking(data) }, [])
  return { tracking, error, setError, load, replace }
}

// A clearly separate, in-browser preview (see lib/trackingDemo.js).
function useDemo() {
  const [demo, setDemo] = useState(null)
  const [seconds, setSeconds] = useState(0)

  useEffect(() => {
    if (!demo) return undefined
    const timer = setInterval(() => setSeconds((s) => Math.min(DEMO_SECONDS, s + 1)), 1000)
    return () => clearInterval(timer)
  }, [demo])

  async function start(tracking) {
    const scene = demoScene(tracking)
    if (!scene) return
    const route = await demoRoute(scene)
    setSeconds(0)
    setDemo({ scene, route })
  }

  return { demo, seconds, start, stop: () => setDemo(null) }
}

// Everything about one order's delivery. Mount with `key={orderId}`.
export default function LiveTracking({ orderId }) {
  const { tracking: real, error, setError, load, replace } = useTracking(orderId)
  const { demo, seconds, start, stop } = useDemo()
  const [key, setKey] = useState('')
  const [picking, setPicking] = useState(false)
  const [picked, setPicked] = useState(null)
  const [saving, setSaving] = useState(false)

  async function save() {
    setSaving(true)
    setError('')
    try {
      replace(await setDestination(orderId, picked))
      cancelPick()
    } catch (e) {
      setError(e.message)
    } finally {
      setSaving(false)
    }
  }

  function pickMyLocation() {
    if (!navigator.geolocation) return setError('This browser cannot share a location. Pick the point on the map.')
    setError('')
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => { setPicking(true); setPicked({ lat: Number(coords.latitude.toFixed(6)), lng: Number(coords.longitude.toFixed(6)) }) },
      () => setError('Your location could not be read. Pick the point on the map.'),
      { timeout: 10000 },
    )
  }

  function cancelPick() { setPicking(false); setPicked(null) }

  const problem = error && (
    <div className="panel-error" role="alert">
      {error}{real && ' Showing the last update.'} <button className="link-btn" onClick={() => load()}>Try again</button>
    </div>
  )
  if (!real) return problem || <div className="muted" role="status">Loading your delivery…</div>

  const view = demo ? demoFrame(real, demo.scene, demo.route, seconds) : real
  const journey = view.journeys.find((j) => j.key === key) || view.journeys[0]
  const { rider, stops } = journey
  const next = nextPickup(journey)
  const step = currentStep(view.steps)
  const cancelled = view.status === 'cancelled'
  const finished = cancelled || view.status === 'delivered'
  const minutes = view.demo ? view.demoMinutes : minutesAway(view.eta.at)
  const groups = [...new Map([...view.journeys.flatMap((j) => j.stops), ...view.unreachable].map((s) => [s.id, s])).values()]

  return (
    <section className="trk" aria-label="Delivery">
      {problem}
      <p className="trk-eyebrow">{view.demo ? 'Simulated Delivery' : 'Delivery'} · #{orderId.slice(0, 8).toUpperCase()}</p>

      {view.journeys.length > 1 && (
        <div className="trk-journeys" role="group" aria-label="Delivery journeys">
          {view.journeys.map((j, i) => (
            <button key={j.key} type="button" aria-pressed={j === journey} onClick={() => setKey(j.key)}>
              Journey {i + 1} · {j.rider?.name || 'No rider yet'}
            </button>
          ))}
        </div>
      )}

      <div className="trk-card">
        <TrackingMap
          key={view.demo ? 'demo' : journey.key}
          destination={view.destination}
          journey={journey}
          demo={view.demo}
          picking={picking}
          picked={picked}
          onPick={setPicked}
        />
        <div className="trk-next">
          <Icon name="mapPin" size={20} />
          <div>
            <small>{next ? `Pickup ${next.sequence} of ${next.of}` : stops.length ? (finished ? 'Delivered to' : 'Delivering to') : 'Pickup'}</small>
            <strong>{next ? `${next.name}, ${next.city}` : stops.length ? view.delivery_address || 'Your delivery point' : 'No pickup within reach of this point'}</strong>
          </div>
        </div>
      </div>

      {!finished && routeSummary(journey.route) && <p className="trk-note">{routeSummary(journey.route)}</p>}

      <div className="trk-status" aria-live="polite">
        <h3><span aria-hidden="true">{cancelled ? '✖' : STEP_ICON[step?.key]}</span> {cancelled ? 'Order cancelled' : step?.label}</h3>
        {!finished && <strong>{minutes == null ? 'ETA pending' : `~${minutes} min`}</strong>}
      </div>
      <ol className="trk-steps" aria-label="Delivery progress">
        {view.steps.map((s) => (
          <li key={s.key} className={`is-${s.state}`} aria-current={s.state === 'current' ? 'step' : undefined}>
            <i />
            <span>{s.label}</span>
            {s.at && <time dateTime={s.at}>{clock(s.at)}</time>}
          </li>
        ))}
      </ol>
      <p className="trk-note">
        {view.eta.at ? `Estimated delivery by ${clock(view.eta.at)}. ` : ''}{view.eta.message}
      </p>

      <div className="trk-rider-card">
        <span className="trk-avatar" aria-hidden="true">{rider ? initials(rider.name) || <Icon name="bike" size={20} /> : <Icon name="search" size={20} />}</span>
        <div>
          <strong>{rider ? rider.name || 'Delivery partner' : 'Finding your delivery partner'}</strong>
          {rider && <span>Assigned rider{rider.vehicle_type ? ` · ${rider.vehicle_type}` : ''}</span>}
          {rider && journey.rider_message && (
            <span>{journey.rider_message}{rider.location?.updated_at && ` Updated ${clock(rider.location.updated_at)}.`}</span>
          )}
        </div>
        {rider?.phone && <a className="trk-call" href={`tel:${rider.phone.replace(/[^+\d]/g, '')}`}><Icon name="phone" size={16} /> Call</a>}
      </div>

      <div className="trk-address">
        <Icon name="mapPin" size={18} />
        <span>{view.delivery_address || 'No delivery address was recorded for this order'}</span>
      </div>

      {view.can_set_destination && (
        <div className="trk-pick">
          {picking ? (
            <>
              <span>{picked ? 'Deliver to the pinned point?' : 'Tap the map where you want this delivered.'}</span>
              <button className="btn-primary" disabled={!picked || saving} onClick={save}>{saving ? 'Saving…' : 'Confirm point'}</button>
              <button className="btn-ghost" onClick={cancelPick}>Cancel</button>
            </>
          ) : (
            <>
              <span>{view.destination ? 'Delivery point wrong?' : 'Set where this order should go.'}</span>
              <button className="link-btn" onClick={() => setPicking(true)}>Set on map</button>
              <button className="link-btn" onClick={pickMyLocation}>Use my location</button>
            </>
          )}
        </div>
      )}

      {groups.map((s) => (
        <div key={s.id} className="trk-items">
          <h4>{s.name}<span>{s.of > 1 ? `Pickup ${s.sequence} of ${s.of}` : s.city}{s.picked_up && ' · collected'}</span></h4>
          {s.reason && <p className="trk-warn">{s.reason}</p>}
          <ul>
            {s.items.map((item) => (
              <li key={item.name}><span>{item.quantity} × {item.name}</span><strong>{inr(item.line_total)}</strong></li>
            ))}
          </ul>
        </div>
      ))}
      <div className="trk-total"><span>Order total</span><strong>{inr(view.total_amount)}</strong></div>

      {DEMO_ALLOWED && (
        <div className="trk-demo">
          <button type="button" className="btn-ghost" onClick={() => (demo ? stop() : start(real))}>
            {demo ? 'Exit demo' : 'Preview with a simulated delivery'}
          </button>
          <span>
            {demo
              ? `Nothing here is real or saved.${demo.scene.sampleDestination ? ' The home pin is a sample point.' : ''}${demo.route.road ? '' : ' Road routing is unavailable, so lines are straight.'}`
              : 'Development preview. Runs only in this browser.'}
          </span>
        </div>
      )}
    </section>
  )
}
