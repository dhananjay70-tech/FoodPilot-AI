import Icon from '../ui/Icon'

// Human-readable presentation for the assistant's tools. Only real tool_calls
// returned by the backend are rendered — nothing is invented.

export const TOOL_META = {
  search_restaurants: { label: 'Restaurant search', done: 'Searched restaurants', icon: 'search' },
  get_menu: { label: 'Menu lookup', done: 'Loaded the menu', icon: 'utensils' },
  add_to_cart: { label: 'Add to cart', done: 'Cart updated', icon: 'plus' },
  view_cart: { label: 'View cart', done: 'Checked your cart', icon: 'basket' },
  preview_order: { label: 'Order preview', done: 'Summary ready', icon: 'receipt' },
  place_order: { label: 'Place order', done: 'Order placed', icon: 'checkCircle' },
  track_order: { label: 'Track order', done: 'Fetched order status', icon: 'bike' },
  cancel_order: { label: 'Cancel order', done: 'Order cancelled', icon: 'x' },
  get_order_history: { label: 'Order history', done: 'Fetched your orders', icon: 'receipt' },
  repeat_order: { label: 'Repeat order', done: 'Added to cart', icon: 'refresh' },
  update_cart_item: { label: 'Update cart', done: 'Cart updated', icon: 'basket' },
  clear_cart: { label: 'Empty cart', done: 'Cart emptied', icon: 'basket' },
  get_profile: { label: 'Profile', done: 'Read your preferences', icon: 'spark' },
}

function describe(call, placed) {
  const meta = TOOL_META[call.name] || { label: call.name, done: 'Done', icon: 'spark' }
  if (call.error_code === 'confirmation_required') return { ...meta, state: 'wait', text: 'Waiting for your confirmation' }
  if (!call.success) return { ...meta, state: 'err', text: call.error_code ? `Failed: ${call.error_code.replace(/_/g, ' ')}` : 'Failed' }
  // a successful place_order without an order is the >₹2,000 second-approval step
  if (call.name === 'place_order' && !placed) return { ...meta, state: 'wait', text: 'Needs a second confirmation' }
  return { ...meta, state: 'ok', text: meta.done }
}

export default function ToolTrace({ toolCalls, placed }) {
  if (!toolCalls?.length) return null
  return (
    <ul className="tool-activity" aria-label="Actions the assistant took">
      {toolCalls.map((call, i) => {
        const d = describe(call, placed)
        return (
          <li key={i} className={`tool-step is-${d.state}`}>
            <span className="tool-step-icon"><Icon name={d.icon} size={13} strokeWidth={2.2} /></span>
            <span className="tool-step-label">{d.label}</span>
            <span className="tool-step-text">{d.text}</span>
          </li>
        )
      })}
    </ul>
  )
}
