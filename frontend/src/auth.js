// Bearer tokens stay in memory. A full reload requires sign-in again.
export const API_BASE = (import.meta.env?.VITE_API_BASE_URL || '/api/v1').replace(/\/+$/, '')
export const SESSION_EXPIRED = 'Your session has expired. Please sign in again.'

let state = { session: null, message: '' }
let expiryTimer
let generation = 0
let logoutPending = false
const listeners = new Set()

export function subscribeSession(listener) {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

export function getSession() { return state.session }
export function getAuthState() { return state }

function scheduleExpiry(session) {
  expiryTimer = setTimeout(() => {
    if (getSession() !== session) return
    if (Date.now() >= session.expiresAt) {
      clearSessionIfCurrent(session, SESSION_EXPIRED)
    } else {
      scheduleExpiry(session)
    }
  }, Math.max(0, Math.min(session.expiresAt - Date.now(), 2_147_483_647)))
}

function publish(session, message = '') {
  clearTimeout(expiryTimer)
  state = { session, message }
  if (session) scheduleExpiry(session)
  for (const listener of listeners) listener()
}

export function clearSessionIfCurrent(session, message = SESSION_EXPIRED) {
  // A delayed response from a previous login must not sign out a new user.
  if (session && getSession() === session) {
    generation += 1
    publish(null, message)
  }
}

export function getActiveSession() {
  const session = getSession()
  if (session && Date.now() >= session.expiresAt) {
    clearSessionIfCurrent(session)
    return null
  }
  return session
}

// Keep the same session identity and expiry when the profile changes.
export function updateSessionUserIfCurrent(session, user) {
  if (!session || getActiveSession() !== session) return false
  if (user?.id !== session.user.id || typeof user.email !== 'string' ||
      user.is_active !== true || (user.display_name != null && typeof user.display_name !== 'string')) {
    throw new Error('Invalid profile response.')
  }
  session.user = user
  publish(session)
  return true
}

export function authHeaders(session = getActiveSession()) {
  return session ? { Authorization: `Bearer ${session.token}` } : {}
}

async function requestAuth(path, options = {}) {
  let response
  try {
    response = await fetch(`${API_BASE}/auth${path}`, {
      ...options,
      cache: 'no-store',
      credentials: 'omit',
      signal: AbortSignal.timeout(20000),
      headers: { Accept: 'application/json', ...(options.headers || {}) },
    })
  } catch {
    throw new Error('Cannot reach the authentication service. Please try again.')
  }
  if (response.status === 401) {
    throw new Error(path === '/login' ? 'Invalid email or password.' : SESSION_EXPIRED)
  }
  if (response.status === 403) throw new Error(path === '/register' ? 'Registration is disabled.' : 'Access denied.')
  if (response.status === 409) throw new Error('Unable to create this account.')
  if (response.status === 422) throw new Error('Please check your email and password fields.')
  if (response.status === 429) throw new Error('Too many requests. Please try again later.')
  if (!response.ok) throw new Error(`Authentication request failed (HTTP ${response.status}).`)
  if (response.status === 204) return null
  return response.json().catch(() => null)
}

export async function signIn(email, password) {
  if (logoutPending) throw new Error('Please wait for sign-out to finish.')
  if (getActiveSession()) throw new Error('Sign out before switching accounts.')
  const attempt = ++generation
  // Conservatively include login and /me request time in the token lifetime.
  const startedAt = Date.now()
  const result = await requestAuth('/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  })
  const token = result?.access_token
  const lifetime = result?.expires_in
  if (typeof token !== 'string' || !token || !Number.isSafeInteger(lifetime) || lifetime <= 0 ||
      !Number.isSafeInteger(startedAt + lifetime * 1000) ||
      (result.token_type != null && String(result.token_type).toLowerCase() !== 'bearer')) {
    throw new Error('Invalid sign-in response.')
  }
  if (attempt !== generation) throw new Error('Sign-in attempt was superseded.')
  const user = await requestAuth('/me', { headers: { Authorization: `Bearer ${token}` } })
  if (attempt !== generation) throw new Error('Sign-in attempt was superseded.')
  if (typeof user?.id !== 'string' || typeof user.email !== 'string' || user.is_active !== true) {
    throw new Error('Unable to verify an active user account.')
  }
  const expiresAt = startedAt + lifetime * 1000
  if (Date.now() >= expiresAt) throw new Error(SESSION_EXPIRED)
  // The generation is a UI key, not a JWT or user identifier.
  const session = { token, user, expiresIn: lifetime, expiresAt, generation: attempt }
  publish(session)
  return session
}

export async function register(email, password) {
  return requestAuth('/register', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  })
}

export async function signOut() {
  if (logoutPending) return
  const session = getSession()
  generation += 1
  logoutPending = true
  publish(null)
  try {
    if (!session) return
    const response = await fetch(`${API_BASE}/auth/logout`, {
      method: 'POST',
      headers: authHeaders(session),
      cache: 'no-store',
      credentials: 'omit',
      signal: AbortSignal.timeout(5000),
    })
    if (!response.ok && response.status !== 401) throw new Error('Revocation failed.')
  } catch {
    throw new Error('Signed out on this device. Server-side session revocation could not be confirmed.')
  } finally {
    logoutPending = false
  }
}
