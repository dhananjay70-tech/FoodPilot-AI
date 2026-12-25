import Icon from '../ui/Icon'

// Human-readable presentation for the 8 MCP tools. Only real tool_calls
// returned by the backend are rendered — nothing is invented.

export const TOOL_META = {
  search_restaurants: { label: 'Restaurant search', doing: 'Searching restaurants…', done: 'Found matching restaurants.' },
  get_menu: { label: 'Menu lookup', doing: 'Fetching menu…', done: 'Menu loaded.' },
  add_to_cart: { label: 'Add to cart', doing: 'Adding dishes to cart…', done: 'Cart updated.' },
  view_cart: { label: 'View cart', doing: 'Checking your cart…', done: 'Cart loaded.' },
  preview_order: { label: 'Order preview', doing: 'Preparing order preview…', done: 'Preview ready — waiting for your confirmation.' },
  place_order: { label: 'Place order', doing: 'Placing your order…', done: 'Order placed.' },
  track_order: { label: 'Track order', doing: 'Tracking your order…', done: 'Order status retrieved.' },
  cancel_order: { label: 'Cancel order', doing: 'Cancelling your order…', done: 'Order cancelled.' },
}

function meta(name) {
  return TOOL_META[name] || { label: name, doing: `${name}…`, done: 'Done.' }
}

export default function ToolTrace({ toolCalls }) {
  if (!toolCalls?.length) return null
  return (
    <div className="tool-trace">
      {toolCalls.map((t, i) => {
        const m = meta(t.name)
        return (
          <details key={i} className={`trace-item ${t.success ? 'trace-ok' : 'trace-err'}`}>
            <summary>
              <span className="trace-icon" aria-hidden>
                <Icon name={t.success ? 'check' : 'x'} size={12} strokeWidth={2.6} />
              </span>
              <span className="trace-label">{m.label}</span>
              <span className="trace-status">
                {t.success ? m.done : (t.error_code ? `Failed: ${t.error_code}` : 'Failed')}
              </span>
            </summary>
            <div className="trace-detail">
              {m.doing}
              {t.error_code && <span className="trace-error-code"> · {t.error_code}</span>}
            </div>
          </details>
        )
      })}
    </div>
  )
}
