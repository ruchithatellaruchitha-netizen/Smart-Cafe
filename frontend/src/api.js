/** API client for the Smart Campus Cafeteria backend. */

let csrfToken = null

export function setCsrfToken(value) {
  csrfToken = value || null
}

export class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

async function request(path, { method = 'GET', body, auth = true } = {}) {
  const headers = { Accept: 'application/json' }
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (auth && csrfToken && method !== 'GET') headers['X-CSRF-Token'] = csrfToken

  let res
  try {
    res = await fetch(path, {
      method,
      headers,
      credentials: 'include',
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError('Could not reach the server. Check your connection and try again.', 0)
  }

  const text = await res.text()
  let data = null
  if (text) {
    try {
      data = JSON.parse(text)
    } catch {
      data = null
    }
  }

  if (!res.ok) {
    let message = data?.detail
    if (!message || typeof message !== 'string') {
      message = `Request failed (${res.status})`
    }
    if (Array.isArray(data?.errors) && data.errors.length) {
      const first = data.errors[0]
      if (first?.msg) message = `${message}: ${first.msg}`
    }
    throw new ApiError(message, res.status)
  }

  return data
}

// ── Authentication ───────────────────────────────────────────────────

export async function login(username, password) {
  const data = await request('/api/auth/login', {
    method: 'POST',
    body: { username, password },
    auth: false,
  })
  setCsrfToken(data.csrfToken)
  return data
}

export async function getSession() {
  try {
    const data = await request('/api/auth/session')
    setCsrfToken(data.csrfToken)
    return data
  } catch (error) {
    if (error.status === 401) return null
    throw error
  }
}

export async function logout() {
  try {
    await request('/api/auth/logout', { method: 'POST' })
  } finally {
    setCsrfToken(null)
  }
}

// ── Read-only status ─────────────────────────────────────────────────

export function getStatus() {
  return request('/api/status')
}

// ── Student chatbot ──────────────────────────────────────────────────

export function getChatbotStatus() {
  return request('/api/chatbot/status')
}

export function sendChatbotMessage(message) {
  return request('/api/chatbot/message', { method: 'POST', body: { message } })
}

// ── Staff menu draft ─────────────────────────────────────────────────

export function getDraftMenu() {
  return request('/api/staff/menu/draft')
}

export function copyYesterdayMenu() {
  return request('/api/staff/menu/draft/copy-from-yesterday', { method: 'POST' })
}

export function addDraftItem(name, status) {
  return request('/api/staff/menu/draft', { method: 'POST', body: { name, status } })
}

export function updateDraftItem(itemId, changes) {
  return request(`/api/staff/menu/draft/${itemId}`, { method: 'PUT', body: changes })
}

export function deleteDraftItem(itemId) {
  return request(`/api/staff/menu/draft/${itemId}`, { method: 'DELETE' })
}

export function publishMenu() {
  return request('/api/staff/menu/publish', { method: 'POST' })
}

// ── Staff seating and closure ────────────────────────────────────────

export function setSeating(busy) {
  return request('/api/staff/seating', { method: 'PUT', body: { busy } })
}

export function setClosure(closed) {
  return request('/api/staff/closure', { method: 'PUT', body: { closed } })
}

// ── Staff timing observations ────────────────────────────────────────

export function startObservation() {
  return request('/api/staff/observations', { method: 'POST' })
}

export function markOrderAccepted(observationId) {
  return request(`/api/staff/observations/${observationId}/accepted`, { method: 'PATCH' })
}

export function markFoodReceived(observationId) {
  return request(`/api/staff/observations/${observationId}/received`, { method: 'PATCH' })
}
