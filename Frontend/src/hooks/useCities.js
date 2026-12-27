import { useCallback, useEffect, useState } from 'react'
import { listCities } from '../services/locationService'

// Cities that have restaurants, from the database.
export function useCities() {
  const [state, setState] = useState({ cities: [], loading: true, error: '' })

  const load = useCallback(() => {
    setState((s) => ({ ...s, loading: true, error: '' }))
    listCities()
      .then((cities) => setState({ cities, loading: false, error: '' }))
      .catch((e) => setState({ cities: [], loading: false, error: e.message }))
  }, [])

  useEffect(load, [load])
  return { ...state, reload: load }
}

// Search suggestions for what has been typed, from the API.
export function useCitySuggestions(query) {
  const term = query.trim()
  const [result, setResult] = useState({ term: '', matches: [], error: '' })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    if (!term) return undefined
    let stale = false // an older search must not replace a newer one
    const timer = setTimeout(() => {
      listCities(term)
        .then((matches) => { if (!stale) setResult({ term, matches, error: '' }) })
        .catch((e) => { if (!stale) setResult({ term, matches: [], error: e.message }) })
    }, 250)
    return () => { stale = true; clearTimeout(timer) }
  }, [term, attempt])

  const retry = useCallback(() => {
    setResult({ term: '', matches: [], error: '' })
    setAttempt((n) => n + 1)
  }, [])

  const ready = term !== '' && result.term === term
  return {
    matches: ready ? result.matches : [],
    error: ready ? result.error : '',
    searching: term !== '' && !ready,
    retry,
  }
}
