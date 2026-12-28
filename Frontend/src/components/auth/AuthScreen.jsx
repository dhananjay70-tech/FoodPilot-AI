import { useEffect, useState } from 'react'
import {
  forgotPassword, login, register, resetPassword, sendOtp, verifyOtp, verifyResetOtp,
} from '../../services/authService'
import { clock, OTP_LENGTH, passwordProblem } from '../../lib/authForm'
import OtpInput from './OtpInput'
import PasswordField from './PasswordField'
import Icon from '../ui/Icon'
import '../../auth.css'

const TITLES = {
  signin: ['Welcome back', 'Sign in to order with FoodPilot AI.'],
  'signin-code': ['Check your email', ''],
  signup: ['Create your account', 'We’ll send a 6-digit code to confirm your Gmail.'],
  'signup-code': ['Verify your Gmail', ''],
  'signup-password': ['Create a password', 'Your email is verified. One last step.'],
  forgot: ['Forgot password?', 'Enter your account’s Gmail and we’ll send a code.'],
  'forgot-code': ['Enter the reset code', ''],
  'forgot-password': ['Set a new password', 'Use one you don’t use anywhere else.'],
}
const STEPS = { signup: 1, 'signup-code': 2, 'signup-password': 3, forgot: 1, 'forgot-code': 2, 'forgot-password': 3 }
// which request sends the code each screen is waiting for
const SENDERS = {
  'signin-code': (email) => sendOtp(email, 'login'),
  'signup-code': (email) => sendOtp(email, 'register'),
  'forgot-code': (email) => forgotPassword(email),
}

// Seconds left before the current code can be re-sent, and before it expires.
function useCountdown(sent) {
  const [now, setNow] = useState(() => Date.now())
  useEffect(() => {
    if (!sent) return undefined
    setNow(Date.now())
    const timer = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [sent])
  const left = (at) => (sent ? Math.max(0, Math.ceil((at - now) / 1000)) : 0)
  return { resend: left(sent?.resendAt), expires: left(sent?.expiresAt) }
}

export default function AuthScreen({ onSignIn, onBack }) {
  const [screen, setScreen] = useState('signin')
  const [method, setMethod] = useState('password')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [code, setCode] = useState('')
  const [ticket, setTicket] = useState('')
  const [token, setToken] = useState('')
  const [sent, setSent] = useState(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const { resend, expires } = useCountdown(sent)
  const address = email.trim().toLowerCase()
  // where the current code went: the email box stays editable while it is being sent
  const codeAddress = sent?.email

  function go(next, message = '') {
    setScreen(next)
    setError('')
    setNotice(message)
    setCode('')
    setPassword('')
    setConfirm('')
  }

  // one request at a time, with its error shown on the current screen
  async function run(action) {
    if (busy) return
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await action()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const sentNow = (to, resendIn, expiresIn) => setSent({
    email: to,
    resendAt: Date.now() + resendIn * 1000,
    expiresAt: Date.now() + expiresIn * 1000,
  })

  // ask for a code, then show the screen that takes it
  function requestCode(next, to = address) {
    run(async () => {
      try {
        const data = await SENDERS[next](to)
        sentNow(to, data.resend_after, data.expires_in)
        go(next)
      } catch (err) {
        // a code went out moments ago: let them enter it
        if (err.code !== 'cooldown') throw err
        sentNow(to, err.retryAfter, 300)
        go(next, 'We sent you a code a moment ago. Enter it below.')
      }
    })
  }

  function submitCode(value) {
    run(async () => {
      try {
        if (screen === 'signin-code') {
          const data = await verifyOtp(codeAddress, value, 'login')
          onSignIn(data.access_token)
        } else if (screen === 'signup-code') {
          const data = await verifyOtp(codeAddress, value, 'register')
          setTicket(data.verification_token)
          go('signup-password')
        } else {
          const data = await verifyResetOtp(codeAddress, value)
          setTicket(data.reset_token)
          go('forgot-password')
        }
      } catch (err) {
        setCode('')
        throw err
      }
    })
  }

  function signInWithPassword() {
    run(async () => {
      const data = await login(address, password)
      onSignIn(data.access_token)
    })
  }

  function newPasswordProblem() {
    return passwordProblem(password) || (password !== confirm ? 'The two passwords don’t match.' : '')
  }

  function createAccount() {
    const problem = newPasswordProblem()
    if (problem) return setError(problem)
    run(async () => {
      await register({ name: name.trim(), email: codeAddress, password, confirmPassword: confirm, verificationToken: ticket })
      try {
        const data = await login(codeAddress, password)
        onSignIn(data.access_token)
      } catch {
        go('signin', 'Account created. Sign in to continue.')
      }
    })
  }

  function saveNewPassword() {
    const problem = newPasswordProblem()
    if (problem) return setError(problem)
    run(async () => {
      const data = await resetPassword({ resetToken: ticket, password, confirmPassword: confirm })
      setMethod('password')
      go('signin', data.message)
    })
  }

  const submit = (action) => (e) => { e.preventDefault(); action() }
  const [title, subtitle] = TITLES[screen]
  const onCodeScreen = screen in SENDERS
  const emailField = (
    <div className="au-field">
      <label htmlFor="au-email">{screen === 'signup' ? 'Gmail address' : 'Email'}</label>
      <input
        id="au-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)}
        placeholder="you@gmail.com" autoComplete="email" autoCapitalize="none" required
      />
    </div>
  )
  const submitButton = (label, working, disabled = false) => (
    <button className="btn-primary au-submit" disabled={busy || disabled}>
      {busy && <span className="au-spin" aria-hidden="true" />}
      {busy ? working : label}
    </button>
  )
  const newPasswords = (
    <>
      <PasswordField
        label="New password" value={password} onChange={setPassword} meter autoFocus
        autoComplete="new-password" hint="At least 8 characters. Longer is stronger."
      />
      <PasswordField
        label="Confirm password" value={confirm} onChange={setConfirm} autoComplete="new-password"
        hint={confirm && password !== confirm ? 'Doesn’t match yet.' : ''}
      />
    </>
  )

  return (
    <div className="au">
      {onBack && (
        <button type="button" className="auth-back" onClick={onBack} aria-label="Back to landing page">
          <Icon name="arrowLeft" size={14} /> Back
        </button>
      )}
      <div className="au-shell">
        <aside className="au-aside" aria-hidden="true">
          <span className="au-logo"><Icon name="bowl" size={24} strokeWidth={1.9} /></span>
          <h2>Good food,<br />one message away.</h2>
          <ul>
            <li><Icon name="sparkles" size={18} /> Order by chatting with your AI agent</li>
            <li><Icon name="checkCircle" size={18} /> Respects your diet, allergens and budget</li>
            <li><Icon name="bike" size={18} /> Follow your order from kitchen to door</li>
          </ul>
        </aside>

        <main className="au-card">
          <p className="au-brand">FoodPilot <em>AI</em></p>
          {STEPS[screen] && (
            <p className="au-steps" aria-label={`Step ${STEPS[screen]} of 3`}>
              {[1, 2, 3].map((n) => <i key={n} className={n <= STEPS[screen] ? 'on' : ''} />)}
            </p>
          )}
          <h1>{title}</h1>
          <p className="au-sub">
            {onCodeScreen ? <>Enter the code sent to <strong>{codeAddress}</strong>.</> : subtitle}
          </p>

          {notice && <p className="au-notice" role="status">{notice}</p>}
          {error && <p className="au-error" role="alert">{error}</p>}

          {screen === 'signin' && (
            <>
              <div className="au-tabs" role="tablist" aria-label="Sign in with">
                {[['password', 'Password'], ['code', 'Email code']].map(([id, label]) => (
                  <button key={id} type="button" role="tab" aria-selected={method === id}
                    onClick={() => { setMethod(id); setError('') }}>{label}</button>
                ))}
              </div>
              <form onSubmit={submit(method === 'password' ? signInWithPassword : () => requestCode('signin-code'))}>
                {emailField}
                {method === 'password' && (
                  <PasswordField label="Password" value={password} onChange={setPassword} autoComplete="current-password" />
                )}
                {method === 'password' && (
                  <button type="button" className="au-link au-forgot" onClick={() => go('forgot')}>Forgot password?</button>
                )}
                {method === 'password'
                  ? submitButton('Sign in', 'Signing in…')
                  : submitButton('Send code', 'Sending…')}
              </form>
              <p className="au-switch">New to FoodPilot? <button type="button" className="au-link" onClick={() => { setEmail(''); go('signup') }}>Create Account</button></p>
              <details className="au-token">
                <summary>Use an access token</summary>
                <form onSubmit={submit(() => { if (token.trim()) onSignIn(token.trim()) })}>
                  <input value={token} onChange={(e) => setToken(e.target.value)} placeholder="Paste JWT / eval token" aria-label="Access token" />
                  <button className="btn-ghost">Continue with token</button>
                </form>
              </details>
            </>
          )}

          {screen === 'signup' && (
            <>
              <form onSubmit={submit(() => requestCode('signup-code'))}>
                <div className="au-field">
                  <label htmlFor="au-name">Full name</label>
                  <input id="au-name" value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" maxLength={120} required pattern=".*\S.*" autoFocus />
                </div>
                {emailField}
                {submitButton('Send code', 'Sending…')}
              </form>
              <p className="au-switch">Already have an account? <button type="button" className="au-link" onClick={() => go('signin')}>Sign in</button></p>
            </>
          )}

          {onCodeScreen && (
            <form onSubmit={submit(() => submitCode(code))}>
              <OtpInput value={code} onChange={setCode} onComplete={submitCode} disabled={busy} invalid={Boolean(error)} />
              <p className="au-timer" aria-live="off">
                {expires > 0 ? `Code expires in ${clock(expires)}` : 'This code has expired. Ask for a new one.'}
              </p>
              {submitButton('Verify code', 'Checking…', code.length < OTP_LENGTH)}
              <p className="au-switch">
                Didn’t get it?{' '}
                {resend > 0
                  ? <span>Resend in {clock(resend)}</span>
                  : <button type="button" className="au-link" disabled={busy} onClick={() => requestCode(screen, codeAddress)}>Resend code</button>}
              </p>
              <p className="au-hint">
                {screen === 'signup-code' ? 'Already registered?' : 'No account for this address?'} We’ve emailed you a note instead of a code.
              </p>
              <button type="button" className="au-link au-change" onClick={() => go(screen === 'signup-code' ? 'signup' : screen === 'forgot-code' ? 'forgot' : 'signin')}>
                Use a different email
              </button>
            </form>
          )}

          {screen === 'signup-password' && (
            <form onSubmit={submit(createAccount)}>
              {newPasswords}
              {submitButton('Create account', 'Creating…')}
              <button type="button" className="au-link au-change" onClick={() => go('signup')}>Start again</button>
            </form>
          )}

          {screen === 'forgot' && (
            <>
              <form onSubmit={submit(() => requestCode('forgot-code'))}>
                {emailField}
                {submitButton('Send reset code', 'Sending…')}
              </form>
              <p className="au-switch"><button type="button" className="au-link" onClick={() => go('signin')}>Back to sign in</button></p>
            </>
          )}

          {screen === 'forgot-password' && (
            <form onSubmit={submit(saveNewPassword)}>
              {newPasswords}
              {submitButton('Reset password', 'Saving…')}
              <button type="button" className="au-link au-change" onClick={() => go('forgot')}>Start again</button>
            </form>
          )}
        </main>
      </div>
    </div>
  )
}
