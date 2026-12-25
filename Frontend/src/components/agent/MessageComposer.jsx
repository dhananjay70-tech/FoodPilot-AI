import { useRef } from 'react'
import Icon from '../ui/Icon'

export const SUGGESTED_PROMPTS = [
  'Find vegetarian food in Delhi.',
  'Show me South Indian restaurants.',
  'Find Jain food under ₹500.',
  'Show me the cheapest dosa.',
  'Add two Mysore Masala Dosas to my cart.',
]

export default function MessageComposer({ onSend, onFocusChange, busy }) {
  const ref = useRef(null)

  function submit(e) {
    e.preventDefault()
    const text = ref.current?.value?.trim()
    if (!text || busy) return
    onSend(text)
    if (ref.current) ref.current.value = ''
  }

  return (
    <form className="composer" onSubmit={submit}>
      <textarea
        ref={ref}
        rows={1}
        maxLength={4000}
        placeholder="Ask for food, check your cart, track an order…"
        aria-label="Message the FoodPilot assistant"
        disabled={busy}
        onFocus={() => onFocusChange?.('listening')}
        onBlur={() => onFocusChange?.(null)}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault()
            submit(e)
          }
        }}
      />
      <button type="submit" disabled={busy} aria-label="Send message">
        <Icon name="send" size={18} strokeWidth={2} />
      </button>
    </form>
  )
}
