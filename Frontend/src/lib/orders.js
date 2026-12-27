// Order states that are still on their way to the customer.
export const ACTIVE_STATUSES = ['placed', 'confirmed', 'preparing', 'out_for_delivery']

export const STATUS_LABELS = {
  placed: 'Placed',
  confirmed: 'Confirmed',
  preparing: 'Preparing',
  out_for_delivery: 'En route',
}

export const isActiveOrder = (order) => ACTIVE_STATUSES.includes(order.status)
