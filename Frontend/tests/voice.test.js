// Run with: node --test tests/*.test.js
import test from 'node:test'
import assert from 'node:assert/strict'
import { encodeWav } from '../src/lib/audio.js'
import { cleanForSpeech, isEcho, pickVoice, toChunks } from '../src/lib/speech.js'

test('encodes 16 kHz mono PCM WAV and clamps samples', () => {
  const view = new DataView(encodeWav(new Float32Array([0, 1, -1, 2])))
  assert.equal(view.byteLength, 44 + 8)
  assert.equal(view.getUint32(24, true), 16000)
  assert.deepEqual([44, 46, 48, 50].map((o) => view.getInt16(o, true)), [0, 32767, -32768, 32767])
})

test('cleans markdown and reads rupees', () => {
  assert.equal(cleanForSpeech('**Paneer** ₹277.'), 'Paneer 277 rupees.')
})

test('splits long replies on sentence ends, including the Hindi danda', () => {
  const chunks = toChunks('पहला वाक्य। '.repeat(40))
  assert.ok(chunks.length > 1 && chunks.every((c) => c.length <= 180))
  assert.ok(toChunks('word '.repeat(100)).every((c) => c.length <= 180))
  assert.deepEqual(toChunks(''), [])
})

test('picks a voice for the reply language', () => {
  const voices = [{ lang: 'en-US', name: 'A' }, { lang: 'en-IN', name: 'B' }, { lang: 'hi_IN', name: 'C' }]
  assert.equal(pickVoice(voices, 'en').name, 'B')
  assert.equal(pickVoice(voices, 'hinglish').name, 'B')
  assert.equal(pickVoice(voices, 'hi').name, 'C')
  assert.equal(pickVoice(voices.slice(0, 2), 'hi'), null)
})

test('recognises our own reply but never short interruptions', () => {
  const reply = 'I found three restaurants near you, which one would you like?'
  assert.equal(isEcho('found three restaurants near you', reply), true)
  assert.equal(isEcho('wait I only want vegetarian restaurants', reply), false)
  assert.equal(isEcho('which one', reply), false)
})
