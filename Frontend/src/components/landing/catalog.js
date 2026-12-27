import { useEffect, useState } from 'react'
import { listCuisines, listDishes, listRestaurants } from '../../services/catalogService'

// Read-only hooks over the public catalog API, so the signed-out page shows the
// same restaurants and dishes as the signed-in app.
function useRequest(load, deps) {
  const [state, setState] = useState({ data: null, error: '' })

  useEffect(() => {
    let live = true
    load()
      .then((data) => { if (live) setState({ data, error: '' }) })
      .catch((e) => { if (live) setState({ data: null, error: e.message }) })
    return () => { live = false }
  }, deps) // eslint-disable-line react-hooks/exhaustive-deps

  return state
}

export function useDishes({ q = '', cuisine = '', vegType = '', maxPrice = '' } = {}) {
  return useRequest(
    () => listDishes({ q, cuisine, vegType, maxPrice, sort: 'rating', limit: 100 }),
    [q, cuisine, vegType, maxPrice],
  )
}

export function useCuisines() {
  return useRequest(listCuisines, []).data || []
}

// best rated restaurants that are open right now
export function useTopRestaurants({ city = '', cuisine = '' } = {}) {
  return useRequest(
    () => listRestaurants({ city, cuisine, isOpen: true, sort: 'rating', limit: 8 }),
    [city, cuisine],
  )
}

// Several sections show the same figures; ask the server once, retry after a failure.
function once(load) {
  let pending
  return () => (pending ??= load().catch((e) => { pending = undefined; throw e }))
}

// Cities that actually have restaurants (the list endpoint returns 100 a page).
const loadCities = once(async () => {
  const cities = new Set()
  for (let offset = 0, total = 1; offset < total; offset += 100) {
    const page = await listRestaurants({ limit: 100, offset })
    page.items.forEach((r) => cities.add(r.city))
    total = page.total
  }
  return [...cities].sort()
})

export function useCities() {
  return useRequest(loadCities, []).data || []
}

// Real catalogue sizes for the headline figures.
const loadTotals = once(async () => {
  const [r, d] = await Promise.all([listRestaurants({ limit: 1 }), listDishes({ limit: 1 })])
  return { restaurants: r.total, dishes: d.total }
})

export function useTotals() {
  return useRequest(loadTotals, []).data
}
