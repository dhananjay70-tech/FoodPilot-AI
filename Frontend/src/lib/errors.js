// Turns a failed response into a message a person can act on. Messages the
// server wrote for the user (a coupon reason, a closed restaurant) pass through.
export function describeError(status, detail, path = '') {
  const text = typeof detail === 'string' ? detail : detail?.message
  if (status === 401 && !path.startsWith('/api/v1/auth/')) return 'Your session has expired. Please sign in again.'
  if (status === 403) return text || 'You don’t have permission to do that.'
  // FastAPI's own wording for a route it does not have
  if (status === 404 && text === 'Not Found') {
    return 'The server doesn’t have this feature yet (404). Restart the backend, then try again.'
  }
  if (status === 422 && Array.isArray(detail)) {
    return `Please check what you entered: ${detail.map((d) => `${d.loc?.at(-1)}: ${d.msg}`).join('; ')}`
  }
  if (status === 500) return 'Something went wrong on the server (500). Please try again.'
  return text || `The request failed (${status}).`
}
