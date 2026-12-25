const base = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/+$/, '')

function describeError(data, status) {
  const detail = data?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    return detail.map((item) => `${item.loc?.join('.') || 'Input'}: ${item.msg || 'Invalid value'}`).join('; ')
  }
  return `Request failed (HTTP ${status}). Check the FastAPI terminal.`
}

async function request(path, { method = 'GET', body, signal } = {}) {
  let response
  try {
    response = await fetch(`${base}${path}`, {
      method,
      signal,
      headers: body !== undefined && !(body instanceof FormData)
        ? { 'Content-Type': 'application/json', Accept: 'application/json' }
        : { Accept: 'application/json' },
      body: body === undefined ? undefined :
        body instanceof FormData ? body : JSON.stringify(body),
    })
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw new Error('Cannot reach FastAPI. Start the backend and check its address.')
  }

  if (response.status === 204) return null
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    throw new Error(describeError(data, response.status))
  }
  if (data === null) throw new Error('FastAPI returned an unexpected response. Check the API base URL.')
  return data
}

const segment = (value) => encodeURIComponent(value)

export const api = {
  health: (signal) => request('/health', { signal }),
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
