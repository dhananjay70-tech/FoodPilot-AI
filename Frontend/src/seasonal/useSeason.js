import { useEffect, useState } from 'react'
import { activeFestival, indiaDateKey } from './engine'
import { THEMES } from './themes'

const CALENDAR_URL = `${import.meta.env.BASE_URL}festival-calendar.json`
const RECHECK_MS = 10 * 60 * 1000

// one calendar fetch per day, shared by every mount
let cache = { day: '', request: null }

function loadCalendar(day) {
  if (cache.day !== day) {
    cache = {
      day,
      request: fetch(CALENDAR_URL, { cache: 'no-cache' })
        .then((r) => (r.ok ? r.json() : null))
        .catch(() => null),
    }
  }
  return cache.request
}

// development only: ?theme=diwali previews a theme on any date
function previewFromUrl() {
  if (!import.meta.env.DEV) return ''
  const id = new URLSearchParams(window.location.search).get('theme')
  return THEMES[id] ? id : ''
}

export function useSeason() {
  const [day, setDay] = useState(() => indiaDateKey())
  const [festival, setFestival] = useState(null)
  const [preview, setPreview] = useState(previewFromUrl)

  // setting the same day again does not re-render
  useEffect(() => {
    const check = () => setDay(indiaDateKey())
    const timer = setInterval(check, RECHECK_MS)
    document.addEventListener('visibilitychange', check)
    return () => {
      clearInterval(timer)
      document.removeEventListener('visibilitychange', check)
    }
  }, [])

  useEffect(() => {
    let live = true
    loadCalendar(day).then((calendar) => { if (live) setFestival(activeFestival(calendar, day)) })
    return () => { live = false }
  }, [day])

  const id = preview || (THEMES[festival?.theme] ? festival.theme : 'default')
  const theme = THEMES[id]
  const greeting = preview
    ? (id === 'default' ? '' : `${theme.label} preview`)
    : (festival && id !== 'default' ? festival.greeting : '')

  return {
    id,
    theme,
    greeting,
    setPreview: import.meta.env.DEV ? setPreview : null,
    style: {
      '--fx-accent': theme.accent,
      '--fx-accent2': theme.accent2,
      '--fx-highlight': theme.highlight,
      '--fx-tint': theme.tint,
      '--fx-shade': theme.shade,
    },
  }
}
