import { useCallback, useEffect, useRef, useState } from 'react'
import { encodeWav, releaseVad } from '../lib/audio'
import { createSpeechPlayer } from '../lib/player'
import { cleanForSpeech, isEcho, pickVoice, speechLang, toChunks } from '../lib/speech'
import { synthesizeSpeech, transcribeAudio } from '../services/agentService'

const hasWindow = typeof window !== 'undefined'
const SR = hasWindow ? (window.SpeechRecognition || window.webkitSpeechRecognition || null) : null
const TTS = hasWindow ? window.speechSynthesis : null
const MIC_SUPPORTED = hasWindow && !!(
  window.isSecureContext && navigator.mediaDevices?.getUserMedia &&
  (window.AudioContext || window.webkitAudioContext) && window.WebAssembly
)

// Silero VAD tuning. Probabilities are per 32 ms frame.
export const VAD_CONFIG = {
  positiveSpeechThreshold: 0.6, // above this a frame counts as speech
  negativeSpeechThreshold: 0.4, // below this it counts as silence
  redemptionMs: 1400, // silence needed to end an utterance (covers natural pauses)
  minSpeechMs: 250, // shorter bursts are discarded as noise
  preSpeechPadMs: 400, // audio kept from before speech was detected
}
// While the assistant is talking its own voice can reach the mic, so be stricter.
const WHILE_SPEAKING = { positiveSpeechThreshold: 0.8, minSpeechMs: 400 }

// Voice I/O for the agent: Silero VAD finds utterances, the backend (Sarvam,
// then Whisper) transcribes them, Sarvam TTS speaks replies (speechSynthesis if
// that fails), and speech detected during playback interrupts it. Every flag reflects a real event from those sources.
export function useVoice({ onUtterance, onDictation } = {}) {
  const [session, setSession] = useState('off') // off | starting | on
  // 'conversation': hands-free, each utterance is sent and answered aloud.
  // 'dictate': one utterance is typed into the composer for the user to send.
  const [mode, setMode] = useState('conversation')
  const modeRef = useRef('conversation')
  const cancelRef = useRef(0) // bumped to drop transcriptions still pending
  const uploadsRef = useRef(new Set())
  const onDictationRef = useRef(onDictation)
  onDictationRef.current = onDictation
  const [userSpeaking, setUserSpeaking] = useState(false)
  const [transcribing, setTranscribing] = useState(false)
  const [speaking, setSpeaking] = useState(false)
  const [preparing, setPreparing] = useState(false) // waiting for TTS audio
  const [interrupted, setInterrupted] = useState(false)
  const [interim, setInterim] = useState('')
  const [level, setLevel] = useState(0)
  const [voiceOn, setVoiceOnState] = useState(true)
  const [micError, setMicError] = useState('')
  const [ttsNote, setTtsNote] = useState('')

  const vadRef = useRef(null)
  const sessionRef = useRef(0) // bumping it invalidates everything in flight
  const speakRef = useRef(0)
  const speakingRef = useRef(false)
  const preparingRef = useRef(false)
  const quietRef = useRef([]) // playback waiting for the user to stop talking
  const playerRef = useRef(null)
  const userSpeakingRef = useRef(false)
  const voiceOnRef = useRef(true)
  const spokenTextRef = useRef('')
  const overlapRef = useRef(false) // this utterance started over our speech
  const recRef = useRef(null)
  const interimRef = useRef('')
  const langRef = useRef('en')
  const queueRef = useRef(Promise.resolve())
  const pendingRef = useRef(0)
  const onUtteranceRef = useRef(onUtterance)
  onUtteranceRef.current = onUtterance

  // -- speaking ------------------------------------------------------------
  const setPlayback = useCallback((on) => {
    speakingRef.current = on
    setSpeaking(on)
    const strict = on ? WHILE_SPEAKING : VAD_CONFIG
    vadRef.current?.setOptions({
      positiveSpeechThreshold: strict.positiveSpeechThreshold,
      minSpeechMs: strict.minSpeechMs,
    })
  }, [])

  const setPending = useCallback((on) => {
    preparingRef.current = on
    setPreparing(on)
  }, [])

  const setTalking = useCallback((on) => {
    userSpeakingRef.current = on
    setUserSpeaking(on)
    if (!on) quietRef.current.splice(0).forEach((resume) => resume())
  }, [])

  if (playerRef.current === null) {
    playerRef.current = createSpeechPlayer({
      synthesize: synthesizeSpeech,
      waitUntilQuiet: () => (userSpeakingRef.current
        ? new Promise((resume) => quietRef.current.push(resume))
        : Promise.resolve()),
    })
  }

  const stopSpeaking = useCallback(() => {
    speakRef.current += 1
    playerRef.current.stop()
    TTS?.cancel()
    setPending(false)
    setPlayback(false)
  }, [setPending, setPlayback])

  // used only when server TTS is unavailable
  const speakWithBrowser = useCallback((chunks, language, run) => {
    if (!TTS || !chunks.length) { setPlayback(false); return }
    const voice = pickVoice(TTS.getVoices(), language)
    setTtsNote(language === 'hi' && TTS.getVoices().length && !voice
      ? 'No Hindi voice is installed on this device, so this reply may not be read aloud.' : '')
    chunks.forEach((chunk, i) => {
      const u = new SpeechSynthesisUtterance(chunk)
      if (voice) u.voice = voice
      u.lang = voice?.lang || speechLang(language)
      u.onstart = () => { if (run === speakRef.current) setPlayback(true) }
      const done = () => { if (run === speakRef.current && i === chunks.length - 1) setPlayback(false) }
      u.onend = done
      u.onerror = done
      TTS.speak(u)
    })
  }, [setPlayback])

  const speak = useCallback(async (text, language = 'en') => {
    langRef.current = language
    // never talk over the user
    if (!voiceOnRef.current || userSpeakingRef.current) return
    const clean = cleanForSpeech(text)
    const chunks = toChunks(clean, 400)
    if (!chunks.length) return
    stopSpeaking()
    const run = speakRef.current
    spokenTextRef.current = clean
    setTtsNote('')
    setPending(true)
    const result = await playerRef.current.play(chunks, language, {
      onStart: () => {
        if (run !== speakRef.current) return
        setPending(false)
        setPlayback(true)
      },
    })
    if (run !== speakRef.current) return
    setPending(false)
    if (result.status === 'failed') speakWithBrowser(result.rest, language, run)
    else setPlayback(false)
  }, [setPending, setPlayback, speakWithBrowser, stopSpeaking])

  const setVoiceOn = useCallback((on) => {
    voiceOnRef.current = on
    setVoiceOnState(on)
    if (!on) stopSpeaking()
  }, [stopSpeaking])

  // -- interim transcript (preview only, where the browser offers it) -------
  const stopPreview = useCallback(() => {
    const rec = recRef.current
    recRef.current = null
    interimRef.current = ''
    setInterim('')
    if (rec) { rec.onend = null; rec.onresult = null; try { rec.abort() } catch { /* noop */ } }
  }, [])

  const startPreview = useCallback(() => {
    if (!SR) return
    stopPreview()
    const rec = new SR()
    rec.lang = speechLang(langRef.current)
    rec.continuous = true
    rec.interimResults = true
    let failed = false
    rec.onresult = (e) => {
      if (speakingRef.current) return
      let text = ''
      for (let i = e.resultIndex; i < e.results.length; i++) text += e.results[i][0].transcript
      interimRef.current = text.trim()
      setInterim(interimRef.current)
    }
    rec.onerror = (e) => { if (e.error !== 'no-speech') failed = true }
    rec.onend = () => { if (!failed && recRef.current === rec) { try { rec.start() } catch { /* noop */ } } }
    recRef.current = rec
    try { rec.start() } catch { recRef.current = null }
  }, [stopPreview])

  // -- listening -----------------------------------------------------------
  const handleAudio = useCallback((audio, run) => {
    const overlapped = overlapRef.current
    overlapRef.current = false
    const preview = interimRef.current
    interimRef.current = ''
    setInterim('')
    pendingRef.current += 1
    setTranscribing(true)
    const spokenIn = modeRef.current
    const generation = cancelRef.current
    const cancelled = () => run.discarded || generation !== cancelRef.current
    // one at a time, so utterances reach the agent in the order spoken
    queueRef.current = queueRef.current.then(async () => {
      let text = ''
      if (!cancelled()) {
        const upload = new AbortController()
        uploadsRef.current.add(upload)
        try {
          text = (await transcribeAudio(encodeWav(audio), upload.signal)).text
          setMicError('')
        } catch (err) {
          text = preview // the browser's own transcript, if it produced one
          if (!text && !cancelled()) setMicError(`${err.message} You can keep typing.`)
        }
        uploadsRef.current.delete(upload)
      }
      pendingRef.current -= 1
      if (cancelled()) {
        if (!pendingRef.current) setTranscribing(false)
        return
      }
      if (!pendingRef.current) setTranscribing(false)
      setInterrupted(false)
      if (!text || (overlapped && isEcho(text, spokenTextRef.current))) return
      const deliver = spokenIn === 'dictate' ? onDictationRef : onUtteranceRef
      deliver.current?.(text)
    })
  }, [])

  const runRef = useRef({ discarded: false })

  // Manual stop. Speech already captured is still transcribed unless discarded.
  const stopListening = useCallback(async ({ discard = false } = {}) => {
    sessionRef.current += 1
    const vad = vadRef.current
    vadRef.current = null
    if (discard) runRef.current.discarded = true
    stopPreview()
    setSession('off')
    setTalking(false)
    setInterrupted(false)
    if (vad) await releaseVad(vad)
  }, [setTalking, stopPreview])

  const startListening = useCallback(async (nextMode = 'conversation') => {
    modeRef.current = nextMode
    setMode(nextMode)
    if (!MIC_SUPPORTED) {
      setMicError('Voice input is not supported in this browser — please type instead.')
      return
    }
    const id = ++sessionRef.current
    const run = { discarded: false }
    runRef.current = run
    const live = () => id === sessionRef.current
    setMicError('')
    setSession('starting')
    let vad = null
    try {
      const { MicVAD } = await import('@ricky0123/vad-web') // loaded on first use
      vad = await MicVAD.new({
        ...VAD_CONFIG,
        model: 'v5',
        baseAssetPath: '/vad/',
        onnxWASMBasePath: '/vad/',
        startOnLoad: false,
        submitUserSpeechOnPause: true,
        ortConfig: (ort) => { ort.env.wasm.numThreads = 1; ort.env.logLevel = 'error' },
        onFrameProcessed: (p) => {
          if (userSpeakingRef.current) setLevel(Math.round(p.isSpeech * 10) / 10)
        },
        onSpeechStart: () => setTalking(true),
        // speech long enough to be real: this is the barge-in point
        onSpeechRealStart: () => {
          if (!speakingRef.current && !preparingRef.current) return
          overlapRef.current = true
          stopSpeaking()
          setInterrupted(true)
        },
        onVADMisfire: () => setTalking(false),
        onSpeechEnd: (audio) => {
          setTalking(false)
          handleAudio(audio, run)
          if (modeRef.current === 'dictate') stopListening()
        },
      })
      if (!live()) { await vad.destroy(); return }
      vadRef.current = vad
      await vad.start()
      if (!live()) return
      setSession('on')
      startPreview()
    } catch (err) {
      vad?.destroy().catch(() => {})
      if (!live()) return
      vadRef.current = null
      setSession('off')
      if (err?.name === 'NotAllowedError' || err?.name === 'SecurityError') {
        setMicError('Microphone permission denied — you can keep typing.')
      } else if (err?.name === 'NotFoundError') {
        setMicError('No microphone found — you can keep typing.')
      } else {
        console.error('voice start failed', err)
        setMicError('Could not start voice input — you can keep typing.')
      }
    }
  }, [handleAudio, setTalking, startPreview, stopListening, stopSpeaking])

  // The same button turns its own mode off; the other mode's button switches
  // over without reopening the microphone.
  const toggle = useCallback((nextMode) => {
    if (session !== 'off' && modeRef.current === nextMode) { stopListening(); return }
    stopSpeaking()
    if (session === 'off') { startListening(nextMode); return }
    modeRef.current = nextMode
    setMode(nextMode)
  }, [session, startListening, stopListening, stopSpeaking])
  const toggleMic = useCallback(() => toggle('dictate'), [toggle])
  const toggleVoiceMode = useCallback(() => toggle('conversation'), [toggle])

  // Stop: silence playback and drop speech that has not been delivered yet.
  const cancelPending = useCallback(() => {
    cancelRef.current += 1
    uploadsRef.current.forEach((upload) => upload.abort())
    stopSpeaking()
    if (modeRef.current === 'dictate') stopListening({ discard: true })
  }, [stopListening, stopSpeaking])

  // Release the microphone and silence playback on unmount; nothing is sent.
  useEffect(() => () => {
    stopListening({ discard: true })
    stopSpeaking()
  }, [stopListening, stopSpeaking])

  return {
    session, listening: session === 'on', userSpeaking, transcribing, speaking, preparing,
    interrupted, interim, level, micError, ttsNote, voiceOn, setVoiceOn,
    micSupported: MIC_SUPPORTED, ttsSupported: true,
    startListening, stopListening, toggleMic, toggleVoiceMode, cancelPending, speak, stopSpeaking,
    mode,
  }
}
