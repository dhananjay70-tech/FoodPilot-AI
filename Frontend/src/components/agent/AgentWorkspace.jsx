import { lazy, Suspense, useEffect, useRef } from 'react'
import AgentHeader from './AgentHeader'
import ChatMessage from './ChatMessage'
import MessageComposer from './MessageComposer'
import WelcomeScreen from './WelcomeScreen'
import { useCart } from '../../context/CartContext'
import { useVoice } from '../../hooks/useVoice'
import { actionableMessage } from '../../lib/confirmation'

// WebGL visual is lazy-loaded so the chat stays usable if it fails.
const AgentVisual = lazy(() =>
  import('../ui/ParticleAgent').then((m) => ({ default: m.ParticleAgent }))
)

// agent state -> ParticleAgent pose
const PARTICLE_FOR_STATUS = {
  idle: 'idle',
  listening: 'listening',
  hearing: 'voice', // rings pulse with the VAD speech probability
  thinking: 'thinking',
  speaking: 'speaking',
  interrupted: 'listening',
  error: 'error',
}

const REVIEW_PROMPT = 'Please preview my order so I can confirm checkout.'

export default function AgentWorkspace({ chat, header }) {
  const { messages, status, queued, send, busy, reset, stop, confirmOrder } = chat
  const { cart } = useCart()
  const bottomRef = useRef(null)
  const composerRef = useRef(null)
  const voice = useVoice({
    onUtterance: (text) => send(text, { voice: true, speak: true }),
    onDictation: (text) => composerRef.current?.insert(text),
  })
  // replies already on screen when this view mounts are not read out again
  const spokenRef = useRef(null)
  if (spokenRef.current === null) spokenRef.current = new Set(messages.map((m) => m.id))

  // Every state comes from a real event: VAD, transcription, request or TTS.
  const agentState = voice.interrupted
    ? 'interrupted'
    : voice.userSpeaking
      ? 'hearing'
      : voice.speaking
        ? 'speaking'
        : (busy || voice.transcribing || voice.preparing)
          ? 'thinking'
          : status === 'error'
            ? 'error'
            : voice.listening ? 'listening' : 'idle'

  // the avatar also shows a microphone problem, which the composer explains
  const avatarState = agentState === 'idle' && voice.micError ? 'error' : agentState

  useEffect(() => {
    const last = messages[messages.length - 1]
    if (last?.role === 'assistant' && last.text && !spokenRef.current.has(last.id)) {
      spokenRef.current.add(last.id)
      if (last.speak && !last.interrupted) voice.speak(last.text, last.language)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [messages])

  useEffect(() => {
    if (messages.length) bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [messages.length, busy])

  // a draft that was dictated still counts as speech for order approval
  function sendTyped(text, { spoken = false } = {}) {
    voice.stopSpeaking()
    send(text, { voice: spoken })
  }

  function stopAll() {
    voice.cancelPending()
    stop()
  }

  function newConversation() {
    voice.stopSpeaking()
    reset()
  }

  // shortcuts only: everything here can also be typed or said
  const reviewAction = cart.item_count > 0 ? [{ label: 'Review my order', prompt: REVIEW_PROMPT }] : []
  const menuActions = [
    { label: 'Find restaurants', icon: 'store', run: () => sendTyped('Show restaurants near me.'), disabled: busy },
    { label: 'View my cart', icon: 'basket', run: () => sendTyped('Show my cart.'), disabled: busy },
    ...reviewAction.map((a) => ({ label: a.label, icon: 'receipt', run: () => sendTyped(a.prompt), disabled: busy })),
    { label: 'Track my order', icon: 'box', run: () => sendTyped('Track my order.'), disabled: busy },
    { label: 'New chat', icon: 'edit', run: newConversation, disabled: busy || !messages.length },
  ]

  // one chip, only right after the cart was shown or changed; never an approval
  const last = messages[messages.length - 1]
  const suggestions = !busy && last?.cart?.items.length && !actionableMessage(messages)
    ? reviewAction
    : []

  return (
    <section className={`workspace ${messages.length ? 'has-chat' : ''}`} aria-label="AI assistant">
      <AgentHeader
        {...header}
        status={agentState}
        voice={voice}
        canReset={!busy && messages.length > 0}
        onReset={newConversation}
      />

      <div className="agent-visual agent-stage" data-state={avatarState} aria-hidden>
        <Suspense fallback={<div className="visual-fallback" />}>
          <AgentVisual state={PARTICLE_FOR_STATUS[avatarState]} level={voice.level} className="agent-canvas" />
        </Suspense>
      </div>

      <div className="chat-scroll" role="log" aria-live="polite" aria-label="Conversation">
        {messages.length === 0 && <WelcomeScreen onPick={sendTyped} />}

        {messages.map((m, i) => (
          <ChatMessage
            key={m.id}
            msg={m}
            confirmBusy={busy}
            canConfirm={m === actionableMessage(messages)}
            onConfirm={confirmOrder}
            onRetry={m.retry && i === messages.length - 1 ? chat.retry : null}
            onViewOrders={() => header.onNavigate('orders')}
            onViewCart={() => header.onNavigate('cart')}
            onAnswer={i === messages.length - 1 ? sendTyped : null}
          />
        ))}

        {queued && (
          <div className="msg msg-user msg-queued">
            <div className="msg-body">
              <div className="msg-bubble">{queued}</div>
              <div className="msg-time">Waiting for the current step to finish…</div>
            </div>
          </div>
        )}
        {busy && (
          <div className="msg msg-assistant">
            <span className="msg-avatar" aria-hidden />
            <div className="msg-body">
              <div className="msg-bubble thinking"><i /><i /><i /><span>Working on your request…</span></div>
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <MessageComposer
        apiRef={composerRef}
        actions={menuActions}
        onSend={sendTyped}
        onStop={stopAll}
        busy={busy}
        voice={voice}
        suggestions={suggestions}
      />
    </section>
  )
}
