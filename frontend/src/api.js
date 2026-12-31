import {
  API_BASE, SESSION_EXPIRED, authHeaders, clearSessionIfCurrent, getActiveSession, updateSessionUserIfCurrent,
} from './auth.js'

function describeError(data, status) {
  if (status === 403) return 'You do not have permission to perform this operation.'
  if (status >= 500) return `Server request failed (HTTP ${status}). Please try again later.`
  if (typeof data?.detail === 'string') return data.detail
  if (Array.isArray(data?.detail)) return 'Please check the submitted fields.'
  return `Request failed (HTTP ${status}).`
}

async function request(path, { method = 'GET', body, signal, publicRequest = false } = {}) {
  const session = getActiveSession()
  if (!publicRequest && !session) throw new Error(SESSION_EXPIRED)
  const multipart = body instanceof FormData
  const assertCurrent = () => {
    if (session !== getActiveSession()) throw new Error(SESSION_EXPIRED)
  }
  let response
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method,
      signal,
      cache: 'no-store',
      credentials: 'omit',
      headers: {
        Accept: 'application/json',
        ...authHeaders(session),
        ...(body !== undefined && !multipart ? { 'Content-Type': 'application/json' } : {}),
      },
      body: body === undefined ? undefined : multipart ? body : JSON.stringify(body),
    })
  } catch (error) {
    if (error.name === 'AbortError') throw error
    assertCurrent()
    throw new Error('Cannot reach FastAPI. Start the backend and check its address.')
  }

  if (response.status === 401) {
    clearSessionIfCurrent(session)
    throw new Error(SESSION_EXPIRED)
  }
  // Ignore responses if logout, expiration or account switching occurred during fetch.
  assertCurrent()
  if (response.status === 204) return null
  const data = await response.json().catch(() => null)
  assertCurrent()
  if (!response.ok) throw new Error(describeError(data, response.status))
  if (data === null) throw new Error('FastAPI returned an unexpected response. Check the API base URL.')
  return data
}

const segment = (value) => encodeURIComponent(value)

export const api = {
  health: (signal) => request('/health', { signal, publicRequest: true }),
  getAIUsage: (signal) => request('/auth/usage', { signal }),
  updateProfile: async (displayName) => {
    const session = getActiveSession()
    const profile = await request('/auth/me', {
      method: 'PATCH', body: { display_name: displayName },
    })
    if (!updateSessionUserIfCurrent(session, profile)) throw new Error(SESSION_EXPIRED)
    return profile
  },
  changePassword: async (currentPassword, newPassword) => {
    const session = getActiveSession()
    await request('/auth/password', {
      method: 'POST', body: { current_password: currentPassword, new_password: newPassword },
    })
    clearSessionIfCurrent(session, 'Password changed. Please sign in with your new password.')
  },
  uploadResume: (file) => {
    const body = new FormData()
    body.append('file', file)
    return request('/resumes/upload', { method: 'POST', body })
  },
  getResume: (id) => request(`/resumes/${segment(id)}`),
  parseResume: (id) => request(`/resumes/${segment(id)}/parse`, { method: 'POST' }),
  embedResume: (id) => request(`/search/resumes/${segment(id)}/embedding`, { method: 'POST' }),
  listJobs: (signal) => request('/jobs/?skip=0&limit=100', { signal }),
  createJob: (body) => request('/jobs/', { method: 'POST', body }),
  getJob: (id) => request(`/jobs/${segment(id)}`),
  parseJob: (id) => request(`/jobs/${segment(id)}/parse`, { method: 'POST' }),
  embedJob: (id) => request(`/search/jobs/${segment(id)}/embedding`, { method: 'POST' }),
  createMatch: (resumeId, jobId, generateRecommendations) => request('/matches/', {
    method: 'POST',
    body: { resume_id: resumeId, job_id: jobId, generate_recommendations: generateRecommendations },
  }),
  listMatches: (signal) => request('/matches/?skip=0&limit=100', { signal }),
  getMatch: (id) => request(`/matches/${segment(id)}`),
  searchJobs: (query, limit) => request('/search/jobs', { method: 'POST', body: { query, limit } }),
  recommendJobs: (resumeId, limit) => request(`/search/resumes/${segment(resumeId)}/jobs?limit=${limit}`),
}

export const isParsed = (record) => !!record?.parsed_data && Object.keys(record.parsed_data).length > 0
export const isUuid = (value) => /^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i.test(value.trim())
export const shortId = (id) => id ? id.slice(0, 8) : '—'
export const dateText = (value) => value ? new Date(value).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' }) : '—'
