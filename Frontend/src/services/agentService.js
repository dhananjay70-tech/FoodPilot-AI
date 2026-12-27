import { api } from './api'

// POST /api/v1/agent/chat — real backend contract:
// { message, conversation_id?, confirm_order?, confirmation_id?, confirmation_step?,
//   input_mode?, request_id? } ->
// { conversation_id, message, tool_calls[], requires_confirmation,
//   confirmation_id, confirmation_step, order_status, language, interrupted }
// No streaming endpoint exists; this is a single JSON round-trip.
export function sendChat({ message, conversationId = null, confirmOrder = false, confirmationId = null, confirmationStep = null, inputMode = 'text', requestId = null }) {
  return api('/api/v1/agent/chat', {
    method: 'POST',
    body: {
      message,
      conversation_id: conversationId,
      confirm_order: confirmOrder,
      confirmation_id: confirmationId,
      confirmation_step: confirmationStep,
      input_mode: inputMode,
      request_id: requestId,
    },
  })
}

export function interruptChat(requestId) {
  return api('/api/v1/agent/interrupt', { method: 'POST', body: { request_id: requestId } })
}

// WAV ArrayBuffer -> { text, language }
export function transcribeAudio(wav, signal) {
  return api('/api/v1/agent/transcribe', { method: 'POST', raw: wav, contentType: 'audio/wav', signal })
}

// Text-to-speech -> MP3 Blob (complete file, not a stream)
export function synthesizeSpeech(text, language, signal) {
  return api('/api/v1/agent/speak', { method: 'POST', body: { text, language }, signal, asBlob: true })
}

export function agentStatus() {
  return api('/api/v1/agent/status')
}
