import { api } from './api'

const post = (path, body) => api(`/api/v1/auth/${path}`, { method: 'POST', body })

export const login = (email, password) => post('login', { email, password })

// purpose: 'register' or 'login'
export const sendOtp = (email, purpose) => post('send-otp', { email, purpose })
export const verifyOtp = (email, otp, purpose) => post('verify-otp', { email, otp, purpose })

export const register = ({ name, email, password, confirmPassword, verificationToken }) => post('register', {
  name, email, password, confirm_password: confirmPassword, verification_token: verificationToken,
})

export const forgotPassword = (email) => post('forgot-password', { email })
export const verifyResetOtp = (email, otp) => post('verify-reset-otp', { email, otp })
export const resetPassword = ({ resetToken, password, confirmPassword }) => post('reset-password', {
  reset_token: resetToken, password, confirm_password: confirmPassword,
})
