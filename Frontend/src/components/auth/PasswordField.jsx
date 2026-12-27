import { useId, useState } from 'react'
import { passwordStrength } from '../../lib/authForm'

// A password box with show/hide, and a strength bar for new passwords.
export default function PasswordField({ label, value, onChange, meter, hint, ...input }) {
  const [shown, setShown] = useState(false)
  const id = useId()
  const strength = meter ? passwordStrength(value) : null

  return (
    <div className="au-field">
      <label htmlFor={id}>{label}</label>
      <div className="au-password">
        <input
          id={id}
          type={shown ? 'text' : 'password'}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          required
          {...input}
        />
        <button
          type="button"
          onClick={() => setShown((v) => !v)}
          aria-pressed={shown}
          aria-label={shown ? `Hide ${label.toLowerCase()}` : `Show ${label.toLowerCase()}`}
        >
          {shown ? 'Hide' : 'Show'}
        </button>
      </div>
      {meter && (
        <div className={`au-meter s${strength.score}`} aria-live="polite">
          <i /><i /><i /><i />
          <span>{strength.label}</span>
        </div>
      )}
      {hint && <small className="au-hint">{hint}</small>}
    </div>
  )
}
