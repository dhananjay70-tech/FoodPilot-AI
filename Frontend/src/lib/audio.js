// VAD output (Float32, 16 kHz mono) -> 16-bit PCM WAV for transcription.
export function encodeWav(samples, sampleRate = 16000) {
  const view = new DataView(new ArrayBuffer(44 + samples.length * 2))
  const ascii = (offset, text) => {
    for (let i = 0; i < text.length; i++) view.setUint8(offset + i, text.charCodeAt(i))
  }
  ascii(0, 'RIFF')
  view.setUint32(4, 36 + samples.length * 2, true)
  ascii(8, 'WAVE')
  ascii(12, 'fmt ')
  view.setUint32(16, 16, true)
  view.setUint16(20, 1, true) // PCM
  view.setUint16(22, 1, true) // mono
  view.setUint32(24, sampleRate, true)
  view.setUint32(28, sampleRate * 2, true)
  view.setUint16(32, 2, true)
  view.setUint16(34, 16, true)
  ascii(36, 'data')
  view.setUint32(40, samples.length * 2, true)
  for (let i = 0; i < samples.length; i++) {
    const s = Math.max(-1, Math.min(1, samples[i]))
    view.setInt16(44 + i * 2, s < 0 ? s * 0x8000 : s * 0x7fff, true)
  }
  return view.buffer
}

// Turn the microphone off. pause() hands over speech in progress; destroy()
// must run even if that fails, or the mic would stay open.
export async function releaseVad(vad) {
  try { await vad.pause() } catch { /* already paused */ }
  try { await vad.destroy() } catch { /* already released */ }
}
