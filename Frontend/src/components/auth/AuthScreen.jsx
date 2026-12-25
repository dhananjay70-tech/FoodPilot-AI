import { useState } from 'react'
import { login, register } from '../../services/authService'
import Icon from '../ui/Icon'

// Reuses the existing auth API: POST /auth/login, /auth/register, and the
// eval-token paste path (POST /api/eval/token is called by the assessor;
// users can also paste a raw JWT).
export default function AuthScreen({ onSignIn, onBack }) {
  const [mode, setMode] = useState('login')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [token, setToken] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e) {
    e.preventDefault()
    setBusy(true); setError('')
    try {
      if (mode === 'register') {
        await register({ name, email, password })
      }
      const data = await login(email, password)
      onSignIn(data.access_token)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  function useToken(e) {
    e.preventDefault()
    const t = token.trim()
    if (t) onSignIn(t)
  }

  return (
    <div className="auth-screen">
      <div className="auth-card">
        {onBack && (
          <button className="auth-back" onClick={onBack} aria-label="Back to landing page">
            <Icon name="arrowLeft" size={14} /> Back
          </button>
        )}
        <div className="auth-brand">
          <span className="brand-mark" aria-hidden><Icon name="bowl" size={22} strokeWidth={1.9} /></span>
          <h1>FoodPilot <em>AI</em></h1>
          <p className="muted">Your AI food-ordering assistant</p>
        </div>

        <div className="auth-tabs" role="tablist">
          <button role="tab" aria-selected={mode === 'login'} className={mode === 'login' ? 'active' : ''} onClick={() => setMode('login')}>Sign in</button>
          <button role="tab" aria-selected={mode === 'register'} className={mode === 'register' ? 'active' : ''} onClick={() => setMode('register')}>Create account</button>
        </div>

        <form onSubmit={submit} className="auth-form">
          {mode === 'register' && (
            <input placeholder="Full name" value={name} onChange={(e) => setName(e.target.value)} required minLength={1} />
          )}
          <input placeholder="Email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
          <input placeholder="Password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required minLength={8} />
          <button className="btn-primary btn-block" disabled={busy}>
            {busy ? 'Please wait…' : mode === 'login' ? 'Sign in' : 'Create account'}
          </button>
        </form>

        <div className="auth-divider"><span>or use an access token</span></div>
        <form onSubmit={useToken} className="auth-form">
          <input placeholder="Paste JWT / eval token" value={token} onChange={(e) => setToken(e.target.value)} />
          <button className="btn-ghost btn-block" type="submit">Continue with token</button>
        </form>

        {error && <p className="auth-error" role="alert">{error}</p>}
      </div>
    </div>
  )
}
