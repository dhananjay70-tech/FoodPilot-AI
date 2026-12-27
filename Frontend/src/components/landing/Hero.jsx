import { useEffect, useRef } from 'react'
import Icon from '../ui/Icon'
import SeasonDecor from '../../seasonal/SeasonDecor'
import StoreBadges from './StoreBadges'
import { useCities, useTotals } from './catalog'

// decorative backdrop only (see public/images/CREDITS.md)
const HERO = `${import.meta.env.BASE_URL}images/hero`

const VIDEO = `${import.meta.env.BASE_URL}videos/hero.mp4`

const stillPlease = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches

// Slow rising embers and steam.
function Embers() {
  const ref = useRef(null)
  useEffect(() => {
    const canvas = ref.current
    const ctx = canvas.getContext('2d')
    if (!ctx || stillPlease()) return undefined
    const resize = () => { canvas.width = canvas.offsetWidth; canvas.height = canvas.offsetHeight }
    resize()
    window.addEventListener('resize', resize)
    const dots = Array.from({ length: 32 }, () => ({
      x: Math.random(), y: Math.random(), r: Math.random() * 2.4 + 0.8,
      v: Math.random() * 0.0007 + 0.0003, warm: Math.random() > 0.6, a: Math.random() * 0.4 + 0.1,
    }))
    let frame
    const draw = () => {
      ctx.clearRect(0, 0, canvas.width, canvas.height)
      for (const d of dots) {
        d.y -= d.v
        if (d.y < 0) { d.y = 1; d.x = Math.random() }
        ctx.beginPath()
        ctx.arc(d.x * canvas.width, d.y * canvas.height, d.r, 0, Math.PI * 2)
        ctx.fillStyle = d.warm ? `rgba(255,160,100,${d.a})` : `rgba(255,255,255,${d.a * 0.35})`
        ctx.fill()
      }
      frame = requestAnimationFrame(draw)
    }
    draw()
    return () => { cancelAnimationFrame(frame); window.removeEventListener('resize', resize) }
  }, [])
  return <canvas ref={ref} className="lx-embers" aria-hidden="true" />
}

// Full-screen photo with a 3D content stage that follows the pointer.
export default function Hero({ season, onAgent, onToast }) {
  const stage = useRef(null)
  const totals = useTotals()
  const cities = useCities()

  function tilt(e) {
    if (e.pointerType !== 'mouse' || stillPlease()) return
    const box = e.currentTarget.getBoundingClientRect()
    const x = (e.clientX - box.left) / box.width - 0.5
    const y = (e.clientY - box.top) / box.height - 0.5
    stage.current.style.transform = `rotateY(${x * 8}deg) rotateX(${-y * 8}deg)`
  }

  return (
    <section className="lx-hero" onPointerMove={tilt} onPointerLeave={() => { stage.current.style.transform = '' }}>
      <img
        className="lx-hero-bg"
        src={`${HERO}-1600.jpg`}
        srcSet={`${HERO}-800.jpg 800w, ${HERO}-1600.jpg 1600w`}
        sizes="100vw"
        alt=""
        fetchPriority="high"
      />
      {!stillPlease() && (
        <video
          className="lx-hero-bg lx-hero-video"
          src={VIDEO}
          autoPlay
          loop
          muted
          playsInline
          aria-hidden="true"
          // a file that cannot play leaves the photo underneath
          onError={(e) => { e.currentTarget.hidden = true }}
        />
      )}
      <div className="lx-hero-shade" />
      <Embers />
      <SeasonDecor theme={season.theme} />

      {totals && cities.length > 0 && (
        <div className="lx-float lx-float-left">
          <span className="lx-float-icon"><Icon name="utensils" size={18} /></span>
          <div>
            <small>Live menu</small>
            <strong>{totals.dishes.toLocaleString('en-IN')} dishes</strong>
            <span>{totals.restaurants} restaurants · {cities.length} cities</span>
          </div>
        </div>
      )}
      <div className="lx-float lx-float-right">
        <span className="lx-float-icon"><Icon name="lock" size={18} /></span>
        <div>
          <small>You stay in control</small>
          <strong>You confirm every order</strong>
          <span>Nothing is placed without your yes</span>
        </div>
      </div>

      <div ref={stage} className="lx-stage">
        <p className="lx-pill lx-depth-1">
          <span className="lx-dot" /> {season.greeting || 'FoodPilot AI Agent · Ready when you are'}
        </p>
        <p className="lx-wordmark lx-depth-2">Food Pilot<i /></p>
        <h1 className="lx-depth-2">India’s #1 AI food delivery app</h1>
        <div className="lx-cta lx-depth-3">
          <button type="button" className="lx-btn lx-btn-primary lx-btn-big" onClick={() => onAgent?.('')}>
            <Icon name="sparkles" size={18} /> Order by AI Agent <span aria-hidden="true">→</span>
          </button>
          <a className="lx-btn lx-btn-glass lx-btn-big" href="#lp-menu">
            <Icon name="utensils" size={16} /> Explore Menu
          </a>
        </div>
        <p className="lx-hero-sub lx-depth-1">
          Speak or type your craving. The AI searches real menus, respects your diet and
          allergies, and fills your cart. You approve before anything is ordered.
        </p>
        <div className="lx-depth-1"><StoreBadges onToast={onToast} /></div>
      </div>

      <a className="lx-scroll" href="#lp-menu">Scroll down <span aria-hidden="true">⌄⌄</span></a>
    </section>
  )
}
