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
