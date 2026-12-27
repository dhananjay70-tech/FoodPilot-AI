// Pure helpers for the sign-in and sign-up screens. The server enforces the
// real rules; these only guide the person typing.

export const OTP_LENGTH = 6
export const PASSWORD_MIN = 8
const PASSWORD_MAX_BYTES = 72

const COMMON = /^(password|passw0rd|12345678|123456789|qwerty|iloveyou|welcome|foodpilot)/i

export function passwordProblem(password) {
  if (password.length < PASSWORD_MIN) return `Use at least ${PASSWORD_MIN} characters.`
  if (new TextEncoder().encode(password).length > PASSWORD_MAX_BYTES) return 'That password is too long.'
  return ''
}

// 0 (empty) to 4
export function passwordStrength(password) {
  if (!password) return { score: 0, label: '' }
  const points = [
    password.length >= PASSWORD_MIN,
    password.length >= 12,
    /[a-z]/.test(password) && /[A-Z]/.test(password),
    /\d/.test(password) && /[^A-Za-z0-9]/.test(password),
  ].filter(Boolean).length
  const weak = password.length < PASSWORD_MIN || COMMON.test(password) || /^(.)\1*$/.test(password)
  const score = weak ? 1 : Math.max(1, points)
  return { score, label: ['', 'Weak', 'Fair', 'Good', 'Strong'][score] }
}

// The code after `text` was typed or pasted into box `index`, and the box to
// focus next. The code is kept without gaps.
export function enterDigits(code, index, text) {
  const at = Math.min(index, code.length)
  let digits = text.replace(/\D/g, '')
  // a filled box that was typed into holds the old digit plus the new one
  if (digits.length === 2 && digits.includes(code[at])) digits = digits.replace(code[at], '')
  if (!digits) return { code, focus: at }
  // a whole code replaces what is there, wherever it lands
  const start = digits.length >= OTP_LENGTH ? 0 : at
  const next = (code.slice(0, start) + digits + code.slice(start + digits.length)).slice(0, OTP_LENGTH)
  return { code: next, focus: Math.min(start + digits.length, OTP_LENGTH - 1) }
}

export function eraseDigit(code, index) {
  if (index < code.length) return { code: code.slice(0, index) + code.slice(index + 1), focus: index }
  return { code: code.slice(0, -1), focus: Math.max(0, code.length - 1) }
}

export function clock(seconds) {
  const s = Math.max(0, Math.ceil(seconds))
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}
