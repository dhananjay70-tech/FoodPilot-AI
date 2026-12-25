import { api } from './api'

export function login(email, password) {
  return api('/api/v1/auth/login', {
    method: 'POST',
    body: { email, password },
  })
}

export function register({ name, email, password }) {
  return api('/api/v1/auth/register', {
    method: 'POST',
    body: { name, email, password },
  })
}
