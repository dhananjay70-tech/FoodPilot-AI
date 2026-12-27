import { api } from './api'

// Cart API — server-calculated prices; the frontend never computes totals.
export function getCart() {
  return api('/api/v1/cart')
}

export function addCartItem(dishId, quantity = 1) {
  return api('/api/v1/cart/items', {
    method: 'POST',
    body: { dish_id: dishId, quantity },
  })
}

export function setCartItemQuantity(itemId, quantity) {
  return api(`/api/v1/cart/items/${itemId}`, {
    method: 'PUT',
    body: { quantity },
  })
}

export function removeCartItem(itemId) {
  return api(`/api/v1/cart/items/${itemId}`, { method: 'DELETE' })
}

export function applyCoupon(code) {
  return api('/api/v1/cart/coupon', { method: 'POST', body: { code } })
}

export function removeCoupon() {
  return api('/api/v1/cart/coupon', { method: 'DELETE' })
}

export function listOffers() {
  return api('/api/v1/offers')
}

export function clearCart() {
  return api('/api/v1/cart', { method: 'DELETE' })
}
