export const inr = (v) => `₹${Number(v ?? 0).toLocaleString('en-IN', { maximumFractionDigits: 2 })}`

// The restaurant dataset records a city and coordinates, never a street address.
export const ADDRESS_UNAVAILABLE = 'Address unavailable'

export const ORDER_STEPS = ['placed', 'confirmed', 'preparing', 'out_for_delivery', 'delivered']

export const STATUS_LABEL = {
  placed: 'Placed', confirmed: 'Confirmed', preparing: 'Preparing',
  out_for_delivery: 'Out for delivery', delivered: 'Delivered', cancelled: 'Cancelled',
}
