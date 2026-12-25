import { useState } from 'react'
import ToolTrace from './ToolTrace'
import OrderPreview from '../orders/OrderPreview'

function formatTime(ts) {
  try {
    return new Date(ts).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  } catch {
    return ''
  }
}

export default function ChatMessage({ msg, onConfirm, onDismissConfirm, confirmBusy }) {
  const [dismissed, setDismissed] = useState(false)
  const isUser = msg.role === 'user'

  return (
    <div className={`msg ${isUser ? 'msg-user' : 'msg-assistant'}`}>
      <div className="msg-bubble">
        <div className="msg-text">{msg.text}</div>
        {!isUser && msg.toolCalls?.length > 0 && <ToolTrace toolCalls={msg.toolCalls} />}
        {!isUser && msg.requiresConfirmation && msg.confirmationId && !dismissed && (
          <OrderPreview
            busy={confirmBusy}
            onConfirm={() => onConfirm(msg.id)}
            onDismiss={() => setDismissed(true)}
          />
        )}
        {msg.orderStatus === 'placed' && (
          <div className="order-placed-note">Order placed — check My Orders for details.</div>
        )}
      </div>
      <div className="msg-time">{formatTime(msg.timestamp)}</div>
    </div>
  )
}
