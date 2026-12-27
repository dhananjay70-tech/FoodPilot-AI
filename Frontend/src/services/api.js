// Centralized API client. Attaches the stored JWT, parses JSON, and
// normalizes errors. The Gemini key never reaches the frontend — only the
// backend talks to Gemini.

import { describeError } from '../lib/errors'

// VITE_API_BASE_URL is read at build time. The localhost fallback is for
// `npm run dev` only, so a production build never points at the visitor's machine.
const API_BASE = (import.meta.env.VITE_API_BASE_URL
  || (import.meta.env.DEV ? 'http://localhost:8000' : '')).replace(/\/+$/, '')

let getToken = () => localStorage.getItem('fp_token') || ''
let onUnauthorized = null

export function configureApi({ tokenGetter, unauthorizedHandler } = {}) {
  if (tokenGetter) getToken = tokenGetter
  if (unauthorizedHandler) onUnauthorized = unauthorizedHandler
}

export class ApiError extends Error {
  constructor(status, detail) {
    super(typeof detail === 'string' ? detail : detail?.message || 'Request failed')
    this.status = status
    this.code = detail?.code || null
    this.retryAfter = detail?.retry_after || 0
  }
}

export async function api(path, { method = 'GET', body, raw, contentType, signal, asBlob = false } = {}) {
  const headers = { Accept: 'application/json' }
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (raw !== undefined) headers['Content-Type'] = contentType

  let res
  try {
    res = await fetch(`${API_BASE}${path}`, {
      method,
      headers,
      signal,
      body: raw ?? (body !== undefined ? JSON.stringify(body) : undefined),
    })
  } catch {
    if (signal?.aborted) throw new ApiError(0, 'Request cancelled')
    throw new ApiError(0, 'Couldn’t reach the server. Check that the backend is running, then try again.')
  }

  if (res.status === 401 && onUnauthorized) onUnauthorized()

  if (asBlob && res.ok) return res.blob()

  let data = null
  const text = await res.text()
  if (text) {
    try { data = JSON.parse(text) } catch { data = { detail: text } }
  }
  if (!res.ok) {
    const detail = data?.detail
    const error = new ApiError(res.status, detail)
    error.message = describeError(res.status, detail, path)
    throw error
  }
  return data
}
