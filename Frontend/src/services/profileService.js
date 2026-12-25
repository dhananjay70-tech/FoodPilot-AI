import { api } from './api'

export function getMe() {
  return api('/api/v1/auth/me')
}

export function getProfile() {
  return api('/api/v1/profile')
}

export function updateProfile(fields) {
  return api('/api/v1/profile', { method: 'PUT', body: fields })
}
