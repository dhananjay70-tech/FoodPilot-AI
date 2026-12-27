import { api } from './api'

export function listOrders({ limit = 20, offset = 0 } = {}) {
  return api(`/api/v1/orders?limit=${limit}&offset=${offset}`)
}

// Totals over every order, grouped into the browser's local months.
export function getOrderStats() {
  return api(`/api/v1/orders/stats?tz_offset_minutes=${-new Date().getTimezoneOffset()}`)
}

// Orders are only placed through the agent's confirmation flow or this
// explicit checkout call — never automatically.
export function checkout(paymentMethod = 'cod', expectedTotal) {
  return api('/api/v1/orders', { method: 'POST', body: { payment_method: paymentMethod, expected_total: expectedTotal } })
}

export function paymentMethods() {
  return api('/api/v1/payments/methods')
}
