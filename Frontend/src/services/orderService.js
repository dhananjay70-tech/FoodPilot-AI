import { api } from './api'

export function listOrders({ limit = 20, offset = 0 } = {}) {
  return api(`/api/v1/orders?limit=${limit}&offset=${offset}`)
}

// Orders are only placed through the agent's confirmation flow or this
// explicit checkout call — never automatically.
export function checkout() {
  return api('/api/v1/orders', { method: 'POST' })
}
