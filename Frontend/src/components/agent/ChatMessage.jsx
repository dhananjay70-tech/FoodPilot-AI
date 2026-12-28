import { useState } from 'react'
import ToolTrace from './ToolTrace'
import ResultCards from './ResultCards'
import Markdown from './Markdown'
import Icon from '../ui/Icon'
import OrderPreview from '../orders/OrderPreview'
import OrderConfirmation from '../orders/OrderConfirmation'
import { CancelCard, CartCard, OrderHistoryCard } from '../orders/ChatCards'

function formatTime(ts) {
  try {
    return new Date(ts).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  } catch {
    return ''
  }
}

export default function ChatMessage({ msg, onConfirm, confirmBusy, canConfirm, onRetry, onViewOrders, onViewCart, onAnswer }) {
  const [dismissed, setDismissed] = useState(false)
  const isUser = msg.role === 'user'
  const hasResults = !isUser && !!msg.results?.restaurants?.length
  const cancelling = !isUser ? msg.cancelConfirmation : null
  const showCart = !isUser && !!msg.cart && !canConfirm
  const hasHistory = !isUser && !!msg.orders?.length
  // the cancel question already shows that order
  const showOrder = !isUser && !!msg.order && msg.order.id !== cancelling?.id
  const hasCard = !isUser && (canConfirm || !!msg.order || showCart || hasHistory || !!cancelling)

  return (
    <article className={`msg ${isUser ? 'msg-user' : 'msg-assistant'} ${hasResults || hasCard ? 'msg-wide' : ''}`}>
      {!isUser && <span className="msg-avatar" aria-hidden><Icon name="sparkles" size={14} /></span>}
      <div className="msg-body">
        {!isUser && msg.toolCalls?.length > 0 && <ToolTrace toolCalls={msg.toolCalls} placed={msg.orderStatus === 'placed'} />}
        <div className={`msg-bubble ${msg.isError ? 'is-error' : ''}`} role={msg.isError ? 'alert' : undefined}>
          {isUser
            ? <div className="msg-text" lang={msg.language === 'hi' ? 'hi' : undefined}>{msg.text}</div>
            : <Markdown text={msg.text} lang={msg.language} />}
          {onRetry && (
            <button className="btn-ghost btn-small msg-retry" onClick={() => onRetry(msg)} disabled={confirmBusy}>
              <Icon name="refresh" size={13} /> Try again
            </button>
          )}
        </div>
        {hasResults && <ResultCards results={msg.results} />}
        {!isUser && canConfirm && (dismissed ? (
          <button className="link-btn" onClick={() => setDismissed(false)}>Show order summary again</button>
        ) : (
          <OrderPreview
            busy={confirmBusy}
            preview={msg.orderPreview}
            step={msg.confirmationStep || 1}
            onConfirm={() => onConfirm(msg)}
            onDismiss={() => setDismissed(true)}
          />
        ))}
        {showCart && <CartCard cart={msg.cart} onViewCart={onViewCart} />}
        {hasHistory && <OrderHistoryCard orders={msg.orders} onViewOrders={onViewOrders} />}
        {cancelling && <CancelCard order={cancelling} onAnswer={onAnswer} busy={confirmBusy} />}
        {showOrder && (
          <OrderConfirmation order={msg.order} justPlaced={msg.orderStatus === 'placed'} onViewOrders={onViewOrders} />
        )}
        {!msg.order && msg.orderStatus === 'placed' && (
          <div className="order-placed-note">Order placed — check My Orders for details.</div>
        )}
        <div className="msg-time">
          {formatTime(msg.timestamp)}
          {msg.language === 'hi' && ' · हिन्दी'}
          {msg.language === 'hinglish' && ' · Hinglish'}
          {msg.interrupted && ' · interrupted'}
        </div>
      </div>
    </article>
  )
}
