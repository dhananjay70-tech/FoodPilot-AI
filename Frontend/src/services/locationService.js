import { api } from './api'

// cities that have restaurants, with counts; `q` returns search suggestions
export function listCities(q) {
  return api(`/api/v1/location/cities${q ? `?${new URLSearchParams({ q })}` : ''}`)
}

export function estimateRestaurantEta(idOrSourceId, lat, lon) {
  const params = new URLSearchParams()
  if (lat != null) params.set('lat', lat)
  if (lon != null) params.set('lng', lon)
  const qs = params.toString()
  return api(`/api/v1/restaurants/${encodeURIComponent(idOrSourceId)}/eta${qs ? `?${qs}` : ''}`)
}
