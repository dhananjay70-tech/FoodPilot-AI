import test from 'node:test'
import assert from 'node:assert/strict'
import { releaseVad } from '../src/lib/audio.js'
import { createSpeechPlayer } from '../src/lib/player.js'

const tick = () => new Promise((r) => setImmediate(r))

function harness({ synthesize, autoEnd = true, ...rest } = {}) {
  const log = { texts: [], audios: [], created: [], revoked: [], signals: [] }
  const player = createSpeechPlayer({
    synthesize: (text, language, signal) => {
      log.texts.push(text)
      log.signals.push(signal)
      return synthesize ? synthesize(text) : Promise.resolve(`blob:${text}`)
    },
    createUrl: (blob) => { log.created.push(blob); return blob },
    revokeUrl: (url) => log.revoked.push(url),
    createAudio: (url) => {
      const audio = {
        url,
        paused: false,
        play() {
          queueMicrotask(() => { this.onplaying?.(); if (autoEnd) queueMicrotask(() => this.onended?.()) })
          return Promise.resolve()
        },
        pause() { this.paused = true },
        removeAttribute() {},
      }
      log.audios.push(audio)
      return audio
    },
    ...rest,
  })
  return { player, log }
}

test('plays every chunk in order and releases each one', async () => {
  const { player, log } = harness()
  let started = 0
  const result = await player.play(['a', 'b'], 'en', { onStart: () => started++ })
  assert.equal(result.status, 'done')
  assert.equal(started, 2)
  assert.deepEqual(log.created, ['blob:a', 'blob:b'])
  assert.deepEqual(log.revoked, log.created)
})

test('interrupting stops playback at once and frees the audio', async () => {
  const { player, log } = harness({ autoEnd: false })
  const result = player.play(['a', 'b'], 'en')
  await tick()
  player.stop()
  assert.equal((await result).status, 'stopped')
  assert.ok(log.audios[0].paused)
  assert.deepEqual(log.revoked, ['blob:a'])
  assert.equal(log.audios.length, 1)
  assert.ok(log.signals.every((s) => s.aborted))
})

test('audio that arrives after an interruption is never played', async () => {
  let deliver
  const { player, log } = harness({ synthesize: () => new Promise((r) => { deliver = r }) })
  const result = player.play(['late'], 'en')
  player.stop()
  deliver('blob:late')
  assert.equal((await result).status, 'stopped')
  assert.equal(log.audios.length, 0)
})

test('waits for the user to finish, and a stop meanwhile cancels', async () => {
  let quiet
  const { player, log } = harness({ waitUntilQuiet: () => new Promise((r) => { quiet = r }) })
  const result = player.play(['a'], 'en')
  await tick()
  assert.equal(log.audios.length, 0)
  player.stop()
  quiet()
  assert.equal((await result).status, 'stopped')
  assert.equal(log.audios.length, 0)
})

test('a failure hands back the unspoken chunks for the browser voice', async () => {
  const { player } = harness({
    synthesize: (text) => (text === 'b' ? Promise.reject(new Error('503')) : Promise.resolve(text)),
  })
  assert.deepEqual(await player.play(['a', 'b', 'c'], 'en'), { status: 'failed', rest: ['b', 'c'] })
})

test('the microphone is released even if pausing fails', async () => {
  const calls = []
  await releaseVad({
    pause: async () => { calls.push('pause'); throw new Error('x') },
    destroy: async () => { calls.push('destroy') },
  })
  assert.deepEqual(calls, ['pause', 'destroy'])
})
