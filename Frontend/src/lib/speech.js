// Pure helpers for spoken replies (no browser APIs, so they can be unit tested).

// Markdown, ids and symbols that should not be read aloud.
export function cleanForSpeech(text) {
  return (text || '')
    .replace(/\[([^\]]*)\]\([^)]*\)/g, '$1')
    .replace(/[#*_`>|~]/g, '')
    .replace(/₹\s?([\d,.]*\d)/g, '$1 rupees')
    .replace(/[ \t]+/g, ' ')
    .trim()
    .slice(0, 1200)
}

// Sentence-sized pieces: long single utterances get cut off in Chrome.
export function toChunks(text, max = 180) {
  const sentences = text.match(/[^.!?।\n]+[.!?।]*/g) || []
  const chunks = []
  for (const sentence of sentences.map((s) => s.trim()).filter(Boolean)) {
    const last = chunks[chunks.length - 1]
    if (last && last.length + sentence.length < max) chunks[chunks.length - 1] = `${last} ${sentence}`
    else chunks.push(...(sentence.match(new RegExp(`.{1,${max}}(\\s|$)|.{1,${max}}`, 'g')) || []).map((s) => s.trim()))
  }
  return chunks
}

// Preference order per reply language. Roman-script Hinglish reads best with an
// Indian English voice; Devanagari needs a Hindi one.
const PREFERRED = { en: ['en-in', 'en'], hi: ['hi'], hinglish: ['en-in', 'hi', 'en'] }

export function pickVoice(voices, language) {
  const tag = (v) => v.lang.toLowerCase().replace('_', '-')
  for (const prefix of PREFERRED[language] || PREFERRED.en) {
    const matches = voices.filter((v) => tag(v).startsWith(prefix))
    if (matches.length) return matches.find((v) => /natural|neural|google/i.test(v.name)) || matches[0]
  }
  return null
}

export const speechLang = (language) => (language === 'hi' ? 'hi-IN' : 'en-IN')

const words = (text) => (text || '').toLowerCase().match(/[\p{L}\p{M}\p{N}]+/gu) || []

// True when what the mic heard is just our own reply coming out of the speakers.
// Short phrases are never treated as echo: "wait", "veg only" must get through.
export function isEcho(heard, spoken) {
  const said = words(heard)
  if (said.length < 4) return false
  const reply = ` ${words(spoken).join(' ')} `
  let repeated = 0
  for (let i = 0; i + 3 <= said.length; i++) {
    if (reply.includes(` ${said.slice(i, i + 3).join(' ')} `)) repeated++
  }
  return repeated / (said.length - 2) >= 0.6
}
