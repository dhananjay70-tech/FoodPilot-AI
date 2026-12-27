import { useState } from 'react'
import AgentWorkspace from './AgentWorkspace'
import CartPanel from '../cart/CartPanel'
import Icon from '../ui/Icon'
import { useAgentChatContext } from '../../context/AgentChatContext'
import '../../agent.css'

const WIDE = '(min-width: 1101px)'

// The assistant screen, used by both the Agent page and the landing overlay:
// header + conversation, with the live cart beside it (a slide-over drawer on
// tablet and mobile).
export default function AgentShell({ onMenu, onClose, onNavigate }) {
  const chat = useAgentChatContext()
  const [cartOpen, setCartOpen] = useState(() => window.matchMedia(WIDE).matches)

  // Checkout goes through the agent so it follows the backend confirmation
  // protocol (preview -> explicit user confirm).
  function requestCheckout() {
    if (!window.matchMedia(WIDE).matches) setCartOpen(false)
    chat.send('Please preview my order so I can confirm checkout.')
  }

  return (
    <div className={`agent-shell ${cartOpen ? 'cart-open' : ''}`}>
      <AgentWorkspace
        chat={chat}
        header={{ onMenu, onClose, onNavigate, cartOpen, onToggleCart: () => setCartOpen((v) => !v) }}
      />
      {cartOpen && (
        <>
          <button className="agent-cart-backdrop" onClick={() => setCartOpen(false)} aria-label="Close cart" tabIndex={-1} />
          <div className="agent-cart">
            <button className="agh-btn agent-cart-close" onClick={() => setCartOpen(false)} aria-label="Close cart">
              <Icon name="x" size={15} />
            </button>
            <CartPanel onCheckout={requestCheckout} />
          </div>
        </>
      )}
    </div>
  )
}
