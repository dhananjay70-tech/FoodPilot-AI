import { api } from './api'

export function listRestaurants({ q = '', city = '', cuisine = '', isOpen, sort = 'name', limit = 24, offset = 0 } = {}) {
  const params = new URLSearchParams()
  if (q) params.set('q', q)
  if (city) params.set('city', city)
  if (cuisine) params.set('cuisine', cuisine)
  if (isOpen !== undefined) params.set('is_open', isOpen)
  params.set('sort', sort)
  params.set('limit', limit)
  params.set('offset', offset)
  return api(`/api/v1/restaurants?${params}`)
}

export function listCuisines() {
  return api('/api/v1/restaurants/cuisines')
}

export function getRestaurant(idOrSourceId) {
  return api(`/api/v1/restaurants/${encodeURIComponent(idOrSourceId)}`)
}

export function getRestaurantEta(idOrSourceId) {
  return api(`/api/v1/restaurants/${encodeURIComponent(idOrSourceId)}/eta`)
}

export function listRestaurantDishes(idOrSourceId, { limit = 50 } = {}) {
  return api(`/api/v1/restaurants/${encodeURIComponent(idOrSourceId)}/dishes?limit=${limit}`)
}

export function listDishes({ q = '', city = '', cuisine = '', vegType = '', maxPrice = '', sort = 'name', limit = 24, offset = 0 } = {}) {
  const params = new URLSearchParams()
  if (q) params.set('q', q)
  if (city) params.set('city', city)
  if (cuisine) params.set('cuisine', cuisine)
  if (vegType) params.set('veg_type', vegType)
  if (maxPrice) params.set('max_price', maxPrice)
  params.set('sort', sort)
  params.set('limit', limit)
  params.set('offset', offset)
  return api(`/api/v1/dishes?${params}`)
}
