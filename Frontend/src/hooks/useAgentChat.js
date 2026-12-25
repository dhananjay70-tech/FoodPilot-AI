import { useCallback, useRef, useState } from 'react'
import { sendChat } from '../services/agentService'

// Drives the agent chat lifecycle. The backend is a single JSON
// request/response (no streaming endpoint), so `status` reflects real
// request phases only — never simulated token streaming.
//
// status -> ParticleAgent state:
//   idle      -> idle
//   listening -> listening   (composer focused)
//   thinking  -> thinking    (request in flight)
//   speaking  -> speaking    (response just arrived, brief)
//   error     -> error       (request failed, brief)
export function useAgentChat({ onResponse } = {}) {
  const [messages, setMessages] = useState([])
  const [conversationId, setConversationId] = useState(null)
  const [status, setStatus] = useState('idle')
  const idRef = useRef(0)
  const timers = useRef([])

  const later = useCallback((fn, ms) => {
    const t = setTimeout(fn, ms)
    timers.current.push(t)
  }, [])

  const push = useCallback((msg) => {
    idRef.current += 1
    const entry = { id: idRef.current, timestamp: Date.now(), ...msg }
    setMessages((m) => [...m, entry])
    return entry.id
  }, [])

  const send = useCallback(async (text, { confirm = false } = {}) => {
    const message = (text ?? '').trim()
    if (!message || status === 'thinking') return null

    push({ role: 'user', text: message })
    setStatus('thinking')

    try {
      const data = await sendChat({
        message,
        conversationId,
        confirmOrder: confirm,
      })
      setConversationId(data.conversation_id)
      push({
        role: 'assistant',
        text: data.message,
        toolCalls: data.tool_calls || [],
        requiresConfirmation: data.requires_confirmation,
        confirmationId: data.confirmation_id,
        orderStatus: data.order_status,
      })
      setStatus('speaking')
      later(() => setStatus('idle'), 1600)
      if (onResponse) onResponse(data)
      return data
    } catch (err) {
      push({
        role: 'assistant',
        text: `Sorry — ${err.message}`,
        toolCalls: [],
        isError: true,
      })
      setStatus('error')
      later(() => setStatus('idle'), 2200)
      return null
    }
  }, [conversationId, status, push, later, onResponse])

  const reset = useCallback(() => {
    setMessages([])
    setConversationId(null)
    setStatus('idle')
  }, [])

  const confirmOrder = useCallback(() => {
    // The user's own click is the approval — sent as an explicit user
    // message plus the confirm_order flag. The backend still decides.
    return send('Yes, place the order.', { confirm: true })
  }, [send])

  return { messages, conversationId, status, send, confirmOrder, reset, busy: status === 'thinking' }
}
