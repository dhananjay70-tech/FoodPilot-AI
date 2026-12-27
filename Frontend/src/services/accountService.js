import { api } from './api'

export const listFavorites = () => api('/api/v1/favorites')
// kind: 'restaurants' | 'dishes'
export const saveFavorite = (kind, id) => api(`/api/v1/favorites/${kind}/${id}`, { method: 'PUT' })
export const removeFavorite = (kind, id) => api(`/api/v1/favorites/${kind}/${id}`, { method: 'DELETE' })

export const listAddresses = () => api('/api/v1/addresses')
export const createAddress = (body) => api('/api/v1/addresses', { method: 'POST', body })
export const updateAddress = (id, body) => api(`/api/v1/addresses/${id}`, { method: 'PUT', body })
export const setDefaultAddress = (id) => api(`/api/v1/addresses/${id}/default`, { method: 'POST' })
export const deleteAddress = (id) => api(`/api/v1/addresses/${id}`, { method: 'DELETE' })

export const reorder = (orderId) => api(`/api/v1/orders/${orderId}/reorder`, { method: 'POST' })
