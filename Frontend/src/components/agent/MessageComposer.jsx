import { useEffect, useImperativeHandle, useRef, useState } from 'react'
import Icon from '../ui/Icon'

// Voice panel: every state shown comes from a real VAD / transcription / TTS
// event, and the level bars follow the detector's speech probability.
function VoicePanel({ voice }) {
  const { session, userSpeaking, transcribing, speaking, preparing, interim, level, micError, ttsNote } = voice
  const talking = speaking || preparing
  let state = null
  if (session === 'starting') state = ['wait', 'Waiting for microphone access', 'Allow it if your browser asks.']
  else if (userSpeaking) state = ['hearing', 'Hearing you', interim]
  else if (transcribing) state = ['wait', 'Transcribing', interim]
  else if (speaking) state = ['speaking', 'Speaking the reply', session === 'on' ? 'Talk to interrupt.' : '']
  else if (preparing) state = ['wait', 'Preparing the spoken reply', '']
  else if (session === 'on') {
    state = voice.mode === 'dictate'
      ? ['listening', 'Dictating', interim || 'Your words go into the box for you to send.']
      : ['listening', 'Listening', interim || 'Just speak.']
  }

  return (
    <>
      {micError && (
        <div className="voice-alert" role="alert">
          <Icon name="alert" size={15} />
          <span>
            {micError}
            {micError.includes('denied') && ' To use voice, allow the microphone in your browser’s site settings.'}
          </span>
        </div>
      )}
      {ttsNote && <div className="voice-alert" role="status"><Icon name="mute" size={15} /><span>{ttsNote}</span></div>}
      {state && (
        <div className={`voice-panel is-${state[0]}`} aria-live="polite">
          <span className="voice-bars" aria-hidden>
            {[0.55, 0.85, 1, 0.75, 0.5].map((w, i) => (
              <i key={i} style={userSpeaking ? { transform: `scaleY(${0.25 + level * w})` } : undefined} />
            ))}
          </span>
          <span className="voice-text">
            <strong>{state[1]}</strong>
            {state[2] && <span>{state[2]}</span>}
          </span>
          {talking && (
            <button type="button" className="voice-action" onClick={voice.stopSpeaking}>
              <Icon name="stop" size={13} /> Stop speaking
            </button>
          )}
          {session !== 'off' && (
            <button type="button" className="voice-action" onClick={() => voice.stopListening()}>
              {voice.mode === 'dictate' ? 'Stop dictating' : 'End voice'}
            </button>
          )}
        </div>
      )}
    </>
  )
}

// "+" menu: only things the assistant can really do.
function ActionMenu({ actions }) {
  const [open, setOpen] = useState(false)
  const ref = useRef(null)

  useEffect(() => {
    if (!open) return
    const close = (e) => {
      if (e.type === 'keydown' ? e.key === 'Escape' : !ref.current?.contains(e.target)) setOpen(false)
    }
    document.addEventListener('pointerdown', close)
    document.addEventListener('keydown', close)
    return () => {
      document.removeEventListener('pointerdown', close)
      document.removeEventListener('keydown', close)
    }
  }, [open])

  return (
    <div className="fpc-menu" ref={ref}>
      <button type="button" className={`fpc-btn fpc-plus ${open ? 'is-on' : ''}`} onClick={() => setOpen((v) => !v)} aria-expanded={open} aria-label="More actions" title="More actions">
        <Icon name="plus" size={20} />
      </button>
      {open && (
        <div className="fpc-menu-drop">
          {actions.map((a) => (
            <button key={a.label} type="button" disabled={a.disabled} onClick={() => { setOpen(false); a.run() }}>
              <Icon name={a.icon} size={15} /> {a.label}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

export default function MessageComposer({ onSend, onStop, busy, voice, suggestions = [], actions = [], apiRef }) {
  const ref = useRef(null)
  const spokenRef = useRef(false) // the draft contains dictated words
  const [empty, setEmpty] = useState(true)
  const [thinkNote, setThinkNote] = useState(false)
  const active = voice.session !== 'off'
  const dictating = active && voice.mode === 'dictate'
  const conversing = active && voice.mode === 'conversation'
  const audioPending = voice.speaking || voice.preparing || voice.transcribing

  function resize() {
    const el = ref.current
    el.style.height = 'auto'
    el.style.height = `${el.scrollHeight}px`
    const blank = !el.value.trim()
    if (blank) spokenRef.current = false
    setEmpty(blank)
  }

  useImperativeHandle(apiRef, () => ({
    insert(text) {
      const el = ref.current
      el.value = `${el.value.trimEnd()} ${text}`.trimStart().slice(0, el.maxLength)
      spokenRef.current = true
      resize()
      el.focus()
    },
  }))

  useEffect(() => {
    if (!thinkNote) return
    const timer = setTimeout(() => setThinkNote(false), 4000)
    return () => clearTimeout(timer)
  }, [thinkNote])

  function submit(e) {
    e.preventDefault()
    const text = ref.current?.value?.trim()
    if (!text || busy) return
    onSend(text, { spoken: spokenRef.current })
    ref.current.value = ''
    resize()
  }

  // one primary slot: stop what is running, else send the draft, else voice mode
  const primary = busy || (empty && audioPending) ? 'stop' : !empty || !voice.micSupported ? 'send' : 'voice'

  return (
    <div className="composer-wrap">
      {suggestions.length > 0 && (
        <div className="composer-suggestions">
          {suggestions.map((s) => (
            <button key={s.label} type="button" className="suggestion-chip" onClick={() => onSend(s.prompt)}>{s.label}</button>
          ))}
        </div>
      )}
      <VoicePanel voice={voice} />
      {thinkNote && <p className="composer-note" role="status">Think mode isn’t available yet. The assistant has no separate reasoning mode.</p>}
      <form className="fp-composer" onSubmit={submit}>
        <ActionMenu actions={actions} />
        <textarea
          ref={ref}
          rows={1}
          maxLength={4000}
          placeholder="Ask FoodPilot AI"
          aria-label="Ask FoodPilot AI"
          onInput={resize}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) submit(e)
          }}
        />
        <button type="button" className="fpc-btn fpc-think" aria-disabled="true" aria-label="Think mode (unavailable)" title="Think mode is not available yet" onClick={() => setThinkNote(true)}>
          <Icon name="bulb" size={17} /> <span>Think</span>
        </button>
        {voice.micSupported && (
          <button
            type="button"
            className={`fpc-btn mic-btn ${dictating ? 'is-listening' : ''}`}
            onClick={voice.toggleMic}
            aria-pressed={dictating}
            aria-label={dictating ? 'Stop dictation' : 'Dictate a message'}
            title={dictating ? 'Stop dictation' : 'Dictate a message'}
          >
            <Icon name="mic" size={19} />
          </button>
        )}
        {primary === 'stop' && (
          <button type="button" className="fpc-primary is-stop" onClick={onStop} aria-label="Stop" title="Stop">
            <Icon name="stop" size={17} />
          </button>
        )}
        {primary === 'send' && (
          <button type="submit" className="fpc-primary" disabled={empty} aria-label="Send message" title="Send">
            <Icon name="send" size={18} />
          </button>
        )}
        {primary === 'voice' && (
          <button
            type="button"
            className={`fpc-primary fpc-voice ${conversing ? 'is-active' : ''}`}
            onClick={voice.toggleVoiceMode}
            aria-pressed={conversing}
            aria-label={conversing ? 'End voice mode' : 'Start voice mode'}
            title={conversing ? 'End voice mode' : 'Talk with FoodPilot AI'}
          >
            <Icon name="waveform" size={20} />
          </button>
        )}
      </form>
      {!voice.micSupported && <p className="composer-note">Voice input isn’t available in this browser.</p>}
    </div>
  )
}
