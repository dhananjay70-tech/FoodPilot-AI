import { api } from './api'

const path = (orderId) => `/api/v1/orders/${encodeURIComponent(orderId)}/tracking`

export function getTracking(orderId, { signal } = {}) {
  return api(path(orderId), { signal })
}

export function setDestination(orderId, { lat, lng }) {
  return api(`${path(orderId)}/destination`, { method: 'PUT', body: { lat, lng } })
}
