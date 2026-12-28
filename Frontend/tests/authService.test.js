import test from 'node:test'
import assert from 'node:assert/strict'
import { fileURLToPath } from 'node:url'
import { createServer } from 'vite'

// Vite loads the service as the app does (extensionless imports, import.meta.env).
test('each code request carries the address it was given', async (t) => {
  const vite = await createServer({
    root: fileURLToPath(new URL('..', import.meta.url)),
    server: { middlewareMode: true, ws: false },
    appType: 'custom',
    logLevel: 'silent',
  })
  t.after(() => vite.close())
  const calls = []
  globalThis.localStorage = { getItem: () => '' }
  t.mock.method(globalThis, 'fetch', async (url, { body }) => {
    calls.push([new URL(url).pathname.split('/').at(-1), JSON.parse(body)])
    return new Response('{}')
  })
  const auth = await vite.ssrLoadModule('/src/services/authService.js')

  for (const email of ['first.person@gmail.com', 'second.person@gmail.com']) {
    calls.length = 0
    await auth.sendOtp(email, 'register')
    await auth.verifyOtp(email, '123456', 'register')
    await auth.register({ name: 'A', email, password: 'p', confirmPassword: 'p', verificationToken: 't' })
    await auth.sendOtp(email, 'login')
    await auth.forgotPassword(email)
    await auth.verifyResetOtp(email, '123456')
    assert.deepEqual(calls.map(([path]) => path),
      ['send-otp', 'verify-otp', 'register', 'send-otp', 'forgot-password', 'verify-reset-otp'])
    assert.deepEqual(calls.map(([, sent]) => sent.email), Array(6).fill(email))
  }
})
