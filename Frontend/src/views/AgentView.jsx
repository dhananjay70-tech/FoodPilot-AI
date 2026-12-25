import { useCallback, useEffect, useRef, useState } from 'react'
import AgentWorkspace from '../components/agent/AgentWorkspace'
import CartPanel from '../components/cart/CartPanel'
import Icon from '../components/ui/Icon'
import { useAgentChat } from '../hooks/useAgentChat'
import { useCart } from '../context/CartContext'
import { getCart } from '../services/cartService'

// The agent workspace: particle visual + chat (center) and the live cart
// panel (right). Cart refreshes after every agent response so tool-driven
// cart changes appear immediately. `agentIntent` lets other views hand the
// assistant a message ({type:'send', text}) or a reset ({type:'reset'}) —
// consumed once via onIntentHandled.
export default function AgentView({ agentIntent, onIntentHandled }) {
  const { refresh } = useCart()
  const [lastOrder, setLastOrder] = useState(null)
  const chatRef = useRef(null)

  const onResponse = useCallback((data) => {
    refresh()
    if (data.order_status === 'placed') {
      // Refresh cart (now empty) and note the placed order.
      getCart().catch(() => {})
      setLastOrder({ status: data.order_status })
    }
  }, [refresh])

  const chat = useAgentChat({ onResponse })
  chatRef.current = chat

  useEffect(() => {
    if (!agentIntent) return
    if (agentIntent.type === 'reset') chat.reset()
    else if (agentIntent.type === 'send' && agentIntent.text) chat.send(agentIntent.text)
    onIntentHandled?.()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [agentIntent])

  function handleConfirm() {
    chatRef.current?.confirmOrder()
  }

  // Checkout button routes through the agent so the order goes through the
  // backend confirmation protocol (preview -> explicit user confirm).
  function requestCheckout() {
    chatRef.current?.send('Please preview my order so I can confirm checkout.')
  }

  return (
    <div className="agent-layout">
      <div className="agent-center">
        <AgentWorkspace chat={chat} onConfirmOrder={handleConfirm} />
        {lastOrder && (
          <div className="order-confirmation order-confirmation-float">
            <div className="order-confirmation-badge"><Icon name="check" size={16} strokeWidth={2.6} /></div>
            <div>
              <strong>Order placed</strong>
              <div className="muted">Track it under My orders.</div>
            </div>
            <button className="link-btn" onClick={() => setLastOrder(null)}>Dismiss</button>
          </div>
        )}
      </div>
      <CartPanel onCheckout={requestCheckout} />
    </div>
  )
}
