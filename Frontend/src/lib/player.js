// Plays a reply as a series of complete audio files (the TTS API is not a
// stream). Dependencies are injected so this can be tested without a browser.
export function createSpeechPlayer({
  synthesize, // (text, language, signal) -> Promise<Blob>
  waitUntilQuiet = () => Promise.resolve(), // don't start over the user
  createAudio = (url) => new Audio(url),
  createUrl = (blob) => URL.createObjectURL(blob),
  revokeUrl = (url) => URL.revokeObjectURL(url),
}) {
  let run = 0
  let abort = null
  let audio = null
  let url = null
  let settle = null

  function release() {
    if (audio) {
      audio.onplaying = audio.onended = audio.onerror = null
      audio.pause()
      audio.removeAttribute('src')
      audio = null
    }
    if (url) {
      revokeUrl(url)
      url = null
    }
  }

  function stop() {
    run += 1 // anything still in flight is now stale and will never play
    abort?.abort()
    abort = null
    release()
    settle?.('stopped')
    settle = null
  }

  // Resolves to { status: 'done' | 'stopped' | 'failed', rest: unplayed chunks }
  async function play(chunks, language, { onStart } = {}) {
    stop()
    const id = run
    const controller = new AbortController()
    abort = controller
    const fetchChunk = (i) => {
      if (i >= chunks.length) return null
      const request = synthesize(chunks[i], language, controller.signal)
      request.catch(() => {}) // handled when awaited
      return request
    }
    let pending = fetchChunk(0)
    for (let i = 0; i < chunks.length; i++) {
      let blob
      try {
        blob = await pending
      } catch {
        return id === run ? { status: 'failed', rest: chunks.slice(i) } : { status: 'stopped', rest: [] }
      }
      if (id !== run) return { status: 'stopped', rest: [] }
      pending = fetchChunk(i + 1)
      await waitUntilQuiet()
      if (id !== run) return { status: 'stopped', rest: [] }

      url = createUrl(blob)
      audio = createAudio(url)
      const outcome = await new Promise((resolve) => {
        settle = resolve
        audio.onplaying = () => onStart?.()
        audio.onended = () => resolve('done')
        audio.onerror = () => resolve('failed')
        audio.play().catch(() => resolve('failed'))
      })
      if (id !== run) return { status: 'stopped', rest: [] }
      settle = null
      release()
      if (outcome !== 'done') return { status: 'failed', rest: chunks.slice(i) }
    }
    return { status: 'done', rest: [] }
  }

  return { play, stop }
}
