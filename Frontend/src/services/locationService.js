import { api } from './api'

// cities that have restaurants, with counts
export function listCities() {
  return api('/api/v1/location/cities')
}

export function nearestCity(lat, lon) {
  return api('/api/v1/location/nearest', { method: 'POST', body: { lat, lon } })
}

export function estimateRestaurantEta(idOrSourceId, lat, lon) {
  const params = new URLSearchParams()
  if (lat != null) params.set('lat', lat)
  if (lon != null) params.set('lng', lon)
  const qs = params.toString()
  return api(`/api/v1/restaurants/${encodeURIComponent(idOrSourceId)}/eta${qs ? `?${qs}` : ''}`)
}
