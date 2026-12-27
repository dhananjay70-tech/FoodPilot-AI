import { useCallback, useEffect, useRef, useState } from 'react'
import LandingNavbar from '../components/landing/LandingNavbar'
import Hero from '../components/landing/Hero'
import MealGrid from '../components/landing/MealGrid'
import RestaurantSection from '../components/landing/RestaurantSection'
import AiShowcase from '../components/landing/AiShowcase'
import StatsBar from '../components/landing/StatsBar'
import AppFeatures from '../components/landing/AppFeatures'
import GoldSection from '../components/landing/GoldSection'
import AppBanner from '../components/landing/AppBanner'
import LandingFooter from '../components/landing/LandingFooter'
import Toast from '../components/landing/Toast'
import { useReveal } from '../components/landing/useReveal'
import { useSeason } from '../seasonal/useSeason'
import { ThemePreview } from '../seasonal/SeasonDecor'
import '../landing.css'

// The landing design keeps its coral colours all year. Festivals add their
// greeting and decorations.
const PALETTE = {
  '--fx-accent': '#e23744',
  '--fx-accent2': '#d81b52',
  '--fx-highlight': '#ff8d98',
  '--fx-tint': '#fff5f6',
  '--fx-shade': '18, 16, 16',
}

// Landing page for signed-out visitors. Restaurants and dishes come from the
// public catalog API; anything that needs an account is remembered and resumed
// after sign-in.
export default function LandingView({ onSignIn, onAgent, onOpenRestaurant, onAddDish }) {
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState('all')
  const [toast, setToast] = useState('')
  const toastTimer = useRef(null)
  const season = useSeason()
  useReveal()

  const showToast = useCallback((msg) => {
    setToast(msg)
    clearTimeout(toastTimer.current)
    toastTimer.current = setTimeout(() => setToast(''), 2600)
  }, [])

  useEffect(() => () => clearTimeout(toastTimer.current), [])

  // ask the server once typing pauses, not on every key
  useEffect(() => {
    const timer = setTimeout(() => setQuery(search), 250)
    return () => clearTimeout(timer)
  }, [search])

  function featureAction(action) {
    if (action === 'agent') onAgent?.('')
    else if (action === 'healthy') onAgent?.('A light, healthy lunch')
    else if (action === 'offers') onSignIn?.()
    else {
      setFilter(action)
      document.getElementById('lp-menu')?.scrollIntoView({ block: 'start' })
    }
  }

  return (
    <div className="landing" id="lp-top" data-season={season.id} style={PALETTE}>
      <a className="lx-skip" href="#lx-main">Skip to content</a>
      <LandingNavbar onSignIn={onSignIn} onAgent={onAgent} />

      <main id="lx-main">
        <Hero season={season} onAgent={onAgent} onToast={showToast} />
        <MealGrid
          search={search}
          query={query}
          onSearch={setSearch}
          filter={filter}
          onFilter={setFilter}
          onAdd={onAddDish}
          onAgent={onAgent}
          onReset={() => { setSearch(''); setQuery(''); setFilter('all') }}
        />
        <RestaurantSection cuisine="" onOpen={onOpenRestaurant} />
        <AiShowcase onAgent={onAgent} />
        <StatsBar />
        <AppFeatures onAction={featureAction} />
        <GoldSection onSignIn={onSignIn} />
        <AppBanner onToast={showToast} />
      </main>

      <LandingFooter />
      <Toast toast={toast} />
      {season.setPreview && <ThemePreview value={season.id} onChange={season.setPreview} />}
    </div>
  )
}
