import { useCallback, useRef, useState } from 'react'
import { interruptChat, sendChat } from '../services/agentService'
import { approvalContext, isForgottenConversation } from '../lib/confirmation'

const newRequestId = () => (
  globalThis.crypto?.randomUUID?.() || `r${Date.now()}${Math.random().toString(36).slice(2)}`
)

// Drives the agent chat lifecycle. The backend is a single JSON
// request/response (no streaming endpoint), so `status` reflects real
// request phases only: idle | thinking | error.
//
// Only one turn is ever in flight. A message sent meanwhile (voice barge-in)
// interrupts that turn and waits for it: aborting the request instead would
// hide whether the server had already changed the cart or placed an order.
export function useAgentChat({ onResponse } = {}) {
  const [messages, setMessages] = useState([])
  const [conversationId, setConversationIdState] = useState(null)
  // Mirror in a ref so send() always uses the latest id synchronously —
  // reset() followed immediately by send() starts a fresh conversation
  // instead of racing the state update.
  const conversationIdRef = useRef(null)
  const setConversationId = useCallback((id) => {
    conversationIdRef.current = id
    setConversationIdState(id)
  }, [])
  const [status, setStatus] = useState('idle')
  const [queued, setQueued] = useState('')
  const idRef = useRef(0)
  const messagesRef = useRef(messages)
  messagesRef.current = messages
  const activeRef = useRef(null) // { requestId, superseded }
  const queueRef = useRef(null) // { text, voice, speak }
  const epochRef = useRef(0) // bumped by reset(); older replies are dropped
  const onResponseRef = useRef(onResponse)
  onResponseRef.current = onResponse

  const push = useCallback((msg) => {
    idRef.current += 1
    const entry = { id: idRef.current, timestamp: Date.now(), ...msg }
    setMessages((m) => [...m, entry])
    return entry.id
  }, [])

  // Ask the server to start no further steps for the current turn.
  const interrupt = useCallback(() => {
    const active = activeRef.current
    if (!active || active.superseded) return
    active.superseded = true
    interruptChat(active.requestId).catch(() => { /* reply is still marked stale */ })
  }, [])

  // Stop button: also forget a message waiting behind the current one.
  const stop = useCallback(() => {
    queueRef.current = null
    setQueued('')
    interrupt()
  }, [interrupt])

  // `voice`: the words came from speech (stricter approval on the server).
  // `speak`: read the reply aloud; only the hands-free voice mode asks for it.
  const send = useCallback(async (text, { confirm = false, retryOf = null, voice = false, speak = false, context = null } = {}) => {
    const message = (text ?? '').trim()
    if (!message) return null
    // what was on screen when the user said it, even if it is sent later
    const seen = context || approvalContext(messagesRef.current)

    if (activeRef.current) {
      // a button click is never queued: it approves what is on screen now
      if (confirm || retryOf) return null
      if (activeRef.current.message === message) return null // double click
      const waiting = queueRef.current
      if (waiting?.text.endsWith(message)) return null // duplicate
      queueRef.current = {
        text: waiting ? `${waiting.text} ${message}` : message,
        voice: voice || !!waiting?.voice,
        speak: speak || !!waiting?.speak,
        context: waiting?.context || seen,
      }
      setQueued(queueRef.current.text)
      interrupt()
      return null
    }

    const epoch = epochRef.current
    const active = { requestId: newRequestId(), superseded: false, message }
    activeRef.current = active
    // A retry replaces the error notice; the original message is already shown.
    if (retryOf) setMessages((m) => m.filter((x) => x.id !== retryOf))
    else push({ role: 'user', text: message })
    setStatus('thinking')

    let data = null
    let failed = false
    try {
      const request = {
        message,
        conversationId: conversationIdRef.current,
        confirmOrder: confirm,
        ...seen,
        inputMode: voice ? 'voice' : 'text',
        requestId: active.requestId,
      }
      data = await sendChat(request).catch((err) => {
        // the server forgot the conversation (restart or expiry). It says so
        // before running anything, so the message is safe to send again.
        if (!isForgottenConversation(err, request.conversationId)) throw err
        return sendChat({ ...request, conversationId: null })
      })
      if (epoch === epochRef.current) {
        setConversationId(data.conversation_id)
        push({
          role: 'assistant',
          text: data.message,
          language: data.language,
          // an outdated reply is shown (it records what ran) but never spoken
          interrupted: active.superseded || data.interrupted,
          speak,
          toolCalls: data.tool_calls || [],
          results: data.results || null,
          requiresConfirmation: data.requires_confirmation,
          confirmationId: data.confirmation_id,
          confirmationStep: data.confirmation_step,
          orderStatus: data.order_status,
          orderPreview: data.order_preview || null,
          order: data.order || null,
          cart: data.cart || null,
          orders: data.orders || [],
          cancelConfirmation: data.cancel_confirmation || null,
        })
      }
      onResponseRef.current?.(data)
    } catch (err) {
      if (epoch === epochRef.current) {
        failed = true
        // `ai_unavailable` is the one failure where the server guarantees that
        // nothing was changed, so only it offers a (manual) retry.
        const retryable = err.code === 'ai_unavailable'
        push({
          role: 'assistant',
          text: retryable ? err.message : `Sorry — ${err.message}`,
          toolCalls: [],
          isError: true,
          speak,
          retry: retryable ? { text: message, confirm, voice, speak, context: seen } : null,
        })
      }
    }

    if (activeRef.current !== active) return data // reset() happened meanwhile
    activeRef.current = null
    const next = queueRef.current
    queueRef.current = null
    setQueued('')
    setStatus(failed && !next ? 'error' : 'idle')
    if (next) send(next.text, { voice: next.voice, speak: next.speak, context: next.context })
    return data
  }, [push, interrupt, setConversationId])

  const reset = useCallback(() => {
    interrupt()
    epochRef.current += 1
    activeRef.current = null
    queueRef.current = null
    setQueued('')
    setMessages([])
    setConversationId(null)
    setStatus('idle')
  }, [interrupt, setConversationId])

  const confirmOrder = useCallback((card) => {
    // The user's own click is the approval — sent as an explicit user
    // message plus the confirm_order flag. The backend still decides.
    if (!card?.confirmationId) return null
    return send('Yes, place the order.', {
      confirm: true,
      context: { confirmationId: card.confirmationId, confirmationStep: card.confirmationStep ?? 1 },
    })
  }, [send])

  const retry = useCallback((msg) => (
    msg.retry ? send(msg.retry.text, { confirm: msg.retry.confirm, voice: msg.retry.voice, speak: msg.retry.speak, context: msg.retry.context, retryOf: msg.id }) : null
  ), [send])

  return {
    messages, conversationId, status, queued, send, retry, confirmOrder, reset,
    interrupt, stop, busy: status === 'thinking',
  }
}
