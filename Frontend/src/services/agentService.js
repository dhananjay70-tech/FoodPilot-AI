import { api } from './api'

// POST /api/v1/agent/chat — real backend contract:
// { message, conversation_id?, confirm_order? } ->
// { conversation_id, message, tool_calls[], requires_confirmation,
//   confirmation_id, order_status }
// No streaming endpoint exists; this is a single JSON round-trip.
export function sendChat({ message, conversationId = null, confirmOrder = false }) {
  return api('/api/v1/agent/chat', {
    method: 'POST',
    body: {
      message,
      conversation_id: conversationId,
      confirm_order: confirmOrder,
    },
  })
}

export function agentStatus() {
  return api('/api/v1/agent/status')
}
