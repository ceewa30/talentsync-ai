import assert from 'node:assert/strict'
import { afterEach, test } from 'node:test'
import {
  authHeaders, clearSessionIfCurrent, getActiveSession, getAuthState, getSession,
  SESSION_EXPIRED, signIn, signOut,
} from '../src/auth.js'
import { api } from '../src/api.js'

const fakeUser = { id: 'test-user', email: 'demo@example.com', is_active: true, role: 'user' }
const json = (data, status = 200) => new Response(JSON.stringify(data), {
  status, headers: { 'Content-Type': 'application/json' },
})
const originalFetch = globalThis.fetch
let nextToken = 0

function mockFetch(other, lifetime = 900) {
  globalThis.fetch = async (url, options) => {
    if (url.endsWith('/auth/login')) return json({ access_token: `test-token-${++nextToken}`, expires_in: lifetime, token_type: 'bearer' })
    if (url.endsWith('/auth/me')) return json(fakeUser)
    return other(url, options)
  }
}

afterEach(() => {
  clearSessionIfCurrent(getSession(), '')
  globalThis.fetch = originalFetch
})

test('protected request cannot be sent without login', async () => {
  globalThis.fetch = () => assert.fail('Unexpected network request')
  await assert.rejects(api.listJobs(), { message: SESSION_EXPIRED })
})

test('login verifies profile and listJobs attaches bearer; multipart leaves boundary to browser', async () => {
  const calls = []
  mockFetch(async (url, options) => { calls.push({ url, options }); return json([]) })
  const session = await signIn(fakeUser.email, 'fake-password')
  await api.listJobs()
  await api.uploadResume(new File(['synthetic'], 'sample.pdf', { type: 'application/pdf' }))
  assert.equal(calls[0].options.headers.Authorization, `Bearer ${session.token}`)
  assert.equal(calls[0].options.cache, 'no-store')
  assert(calls[1].options.body instanceof FormData)
  assert.equal(calls[1].options.headers['Content-Type'], undefined)
})

test('401 clears the active session and displays an expiry message', async () => {
  mockFetch(async () => json({ detail: 'Invalid or expired credentials.' }, 401))
  await signIn(fakeUser.email, 'fake-password')
  await assert.rejects(api.listJobs(), { message: SESSION_EXPIRED })
  assert.equal(getSession(), null)
  assert.equal(getAuthState().message, SESSION_EXPIRED)
})

test('403 does not sign out a valid session', async () => {
  mockFetch(async () => json({ detail: 'Forbidden' }, 403))
  const session = await signIn(fakeUser.email, 'fake-password')
  await assert.rejects(api.listJobs(), /permission/)
  assert.equal(getSession(), session)
})

for (const status of [200, 401]) {
  test(`delayed ${status} from previous session cannot leak data or sign out new user`, async () => {
    let finish
    mockFetch(() => new Promise(resolve => { finish = resolve }))
    const old = await signIn(fakeUser.email, 'fake-password')
    const pending = api.listJobs()
    clearSessionIfCurrent(old)
    const fresh = await signIn(fakeUser.email, 'fake-password')
    finish(json([{ title: 'Old private job' }], status))
    await assert.rejects(pending, { message: SESSION_EXPIRED })
    assert.equal(getSession(), fresh)
  })
}

test('deadline is checked before another API call even if expiry timer has not run', async t => {
  let now = Date.now()
  t.mock.method(Date, 'now', () => now)
  mockFetch(() => assert.fail('Expired token was sent'), 1)
  const session = await signIn(fakeUser.email, 'fake-password')
  now = session.expiresAt + 1
  assert.equal(getActiveSession(), null)
  assert.deepEqual(authHeaders(), {})
  await assert.rejects(api.listJobs(), { message: SESSION_EXPIRED })
})

test('logout removes local session immediately and calls server revocation', async () => {
  let finish
  let logoutHeader
  mockFetch(async (url, options) => {
    assert(url.endsWith('/auth/logout'))
    logoutHeader = options.headers.Authorization
    return new Promise(resolve => { finish = resolve })
  })
  const session = await signIn(fakeUser.email, 'fake-password')
  const pending = signOut()
  assert.equal(getSession(), null)
  assert.equal(logoutHeader, `Bearer ${session.token}`)
  await assert.rejects(signIn(fakeUser.email, 'fake-password'), /wait for sign-out/)
  finish(new Response(null, { status: 204 }))
  await pending
})

test('failed server revocation leaves local session signed out', async () => {
  mockFetch(async () => json({}, 503))
  await signIn(fakeUser.email, 'fake-password')
  await assert.rejects(signOut(), /could not be confirmed/)
  assert.equal(getSession(), null)
})

test('profile update preserves session identity, deadline and publishes changed display name', async () => {
  mockFetch(() => assert.fail('Unexpected route'))
  const baseFetch = globalThis.fetch
  globalThis.fetch = async (url, options) => {
    if (options.method !== 'PATCH') return baseFetch(url, options)
    assert(url.endsWith('/auth/me'))
    assert.equal(options.headers.Authorization, `Bearer ${getSession().token}`)
    assert.deepEqual(JSON.parse(options.body), { display_name: 'Demo User' })
    return json({ ...fakeUser, display_name: 'Demo User' })
  }
  const session = await signIn(fakeUser.email, 'fake-password')
  const deadline = session.expiresAt
  const updated = await api.updateProfile('Demo User')
  assert.equal(updated.display_name, 'Demo User')
  assert.equal(getAuthState().session.user.display_name, 'Demo User')
  assert.equal(getSession(), session)
  assert.equal(session.expiresAt, deadline)
})

test('successful password change sends bearer and signs out without a logout request', async () => {
  let calls = 0
  mockFetch(async (url, options) => {
    calls++
    assert(url.endsWith('/auth/password'))
    assert.equal(options.method, 'POST')
    assert.equal(options.headers.Authorization, `Bearer ${getSession().token}`)
    assert.deepEqual(JSON.parse(options.body), { current_password: 'synthetic-old', new_password: 'synthetic-long-new-password' })
    return new Response(null, { status: 204 })
  })
  await signIn(fakeUser.email, 'fake-password')
  await api.changePassword('synthetic-old', 'synthetic-long-new-password')
  assert.equal(calls, 1)
  assert.equal(getSession(), null)
  assert.match(getAuthState().message, /Password changed/)
})

for (const code of [400, 429]) {
  test(`password change HTTP ${code} retains the authenticated session`, async () => {
    mockFetch(async () => json({ detail: 'Password change denied.' }, code))
    const active = await signIn(fakeUser.email, 'fake-password')
    await assert.rejects(api.changePassword('wrong', 'synthetic-long-new-password'), /Password change denied/)
    assert.equal(getSession(), active)
  })
}
