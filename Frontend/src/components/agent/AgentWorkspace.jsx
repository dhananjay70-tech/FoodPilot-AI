import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import AgentStatus from './AgentStatus'
import ChatMessage from './ChatMessage'
import MessageComposer, { SUGGESTED_PROMPTS } from './MessageComposer'

// WebGL visual is lazy-loaded so the chat stays usable if it fails.
const AgentVisual = lazy(() =>
  import('../ui/ParticleAgent').then((m) => ({ default: m.ParticleAgent }))
)

const PARTICLE_FOR_STATUS = {
  idle: 'idle',
  listening: 'listening',
  thinking: 'thinking',
  speaking: 'speaking',
  error: 'error',
}

export default function AgentWorkspace({ chat, onConfirmOrder }) {
  const { messages, status, send, busy } = chat
  const [focusState, setFocusState] = useState(null)
  const bottomRef = useRef(null)

  // Particle state mirrors real lifecycle events only.
  const particleState = focusState === 'listening' && status === 'idle'
    ? 'listening'
    : (PARTICLE_FOR_STATUS[status] || 'idle')

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [messages.length, busy])

  function handleFocus(value) {
    setFocusState(value)
    if (value === null && status === 'idle') setFocusState(null)
  }

  return (
    <section className="workspace" aria-label="AI assistant">
      <div className="agent-visual">
        <Suspense fallback={<div className="visual-fallback" />}>
          <AgentVisual state={particleState} className="agent-canvas" />
        </Suspense>
        <AgentStatus status={focusState === 'listening' && status === 'idle' ? 'listening' : status} />
      </div>

      <div className="chat-scroll" role="log" aria-live="polite" aria-label="Conversation">
        {messages.length === 0 && (
          <div className="welcome">
            <h2>What are you <b>craving</b>?</h2>
            <p className="muted">
              I can find restaurants, check menus, manage your cart, preview
              orders and track deliveries — all with your dietary needs in mind.
            </p>
            <div className="suggestions">
              {SUGGESTED_PROMPTS.map((p) => (
                <button key={p} className="suggestion-chip" onClick={() => send(p)}>
                  {p}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((m) => (
          <ChatMessage
            key={m.id}
            msg={m}
            confirmBusy={busy}
            onConfirm={onConfirmOrder}
            onDismissConfirm={() => {}}
          />
        ))}

        {busy && <div className="msg msg-assistant"><div className="msg-bubble muted">Working on it…</div></div>}
        <div ref={bottomRef} />
      </div>

      <MessageComposer onSend={send} onFocusChange={handleFocus} busy={busy} />
    </section>
  )
}
