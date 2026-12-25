// Centralized API client. Attaches the stored JWT, parses JSON, and
// normalizes errors. The Gemini key never reaches the frontend — only the
// backend talks to Gemini.

const API_BASE = import.meta.env.VITE_API_BASE || 'http://localhost:8000'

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
  }
}

export async function api(path, { method = 'GET', body } = {}) {
  const headers = { Accept: 'application/json' }
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  if (body !== undefined) headers['Content-Type'] = 'application/json'

  let res
  try {
    res = await fetch(`${API_BASE}${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    })
  } catch {
    throw new ApiError(0, 'Network error — is the backend running?')
  }

  if (res.status === 401 && onUnauthorized) onUnauthorized()

  let data = null
  const text = await res.text()
  if (text) {
    try { data = JSON.parse(text) } catch { data = { detail: text } }
  }
  if (!res.ok) {
    const detail = data?.detail ?? `HTTP ${res.status}`
    throw new ApiError(res.status, detail)
  }
  return data
}
