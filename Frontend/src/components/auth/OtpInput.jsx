import { useEffect, useRef } from 'react'
import { enterDigits, eraseDigit, OTP_LENGTH } from '../../lib/authForm'

// Six boxes that behave like one field: typing moves on, backspace moves back,
// and a pasted or autofilled code fills them all.
export default function OtpInput({ value, onChange, onComplete, disabled, invalid }) {
  const boxes = useRef([])
  const focus = (i) => boxes.current[i]?.focus()

  // also after a wrong code empties the field
  useEffect(() => { if (!value && !disabled) focus(0) }, [value, disabled])

  function apply({ code, focus: next }) {
    if (code !== value) {
      onChange(code)
      if (code.length === OTP_LENGTH) onComplete?.(code)
    }
    focus(next)
  }

  function onKeyDown(e, i) {
    if (e.key === 'Backspace') {
      e.preventDefault()
      apply(eraseDigit(value, i))
    } else if (e.key === 'ArrowLeft') {
      e.preventDefault()
      focus(i - 1)
    } else if (e.key === 'ArrowRight') {
      e.preventDefault()
      focus(i + 1)
    }
  }

  return (
    <div className={`au-otp ${invalid ? 'invalid' : ''}`} role="group" aria-label="6-digit code">
      {Array.from({ length: OTP_LENGTH }, (_, i) => (
        <input
          key={i}
          ref={(el) => { boxes.current[i] = el }}
          value={value[i] || ''}
          inputMode="numeric"
          autoComplete={i === 0 ? 'one-time-code' : 'off'}
          aria-label={`Digit ${i + 1} of ${OTP_LENGTH}`}
          aria-invalid={invalid || undefined}
          disabled={disabled}
          onFocus={(e) => e.target.select()}
          onChange={(e) => apply(enterDigits(value, i, e.target.value))}
          onPaste={(e) => { e.preventDefault(); apply(enterDigits(value, i, e.clipboardData.getData('text'))) }}
          onKeyDown={(e) => onKeyDown(e, i)}
        />
      ))}
    </div>
  )
}
