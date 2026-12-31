// Run after npm run build. Synthetic mock backend; no real accounts or API keys.
import http from 'node:http'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { resolve, sep } from 'node:path'
import { chromium } from 'playwright'

const root = resolve('dist')
const mime = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css' }
let token = '', email = '', nextToken = 0, jobRequests = 0, logoutRequests = 0
let rejectJobs = false
const names = new Map()
const passwords = new Map()
const readBody = async (req) => { let body = ''; for await (const chunk of req) body += chunk; return JSON.parse(body) }
const profile = () => ({ id: `synthetic-user-${nextToken}`, email, display_name: names.get(email) || null, role: 'user', is_active: true })
const json = (res, data, status = 200) => res.writeHead(status, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' }).end(JSON.stringify(data))
const server = http.createServer(async (req, res) => {
  const path = new URL(req.url, 'http://127.0.0.1').pathname
  if (path === '/api/v1/auth/login') {
    const input = await readBody(req)
    if (input.password !== (passwords.get(input.email) || 'synthetic-password')) return json(res, { detail: 'Invalid credentials.' }, 401)
    email = input.email
    token = `synthetic-token-${++nextToken}`
    return json(res, { access_token: token, expires_in: 900, token_type: 'bearer' })
  }
  if (path === '/api/v1/health') return json(res, { status: 'ok' })
  if (path.startsWith('/api/v1/')) {
    if (!token || req.headers.authorization !== `Bearer ${token}`) return json(res, { detail: 'Invalid credentials.' }, 401)
    if (path === '/api/v1/auth/me') {
      if (req.method === 'PATCH') { const input = await readBody(req); names.set(email, input.display_name) }
      return json(res, profile())
    }
    if (path === '/api/v1/auth/usage') return json(res, { requests_used: 2, daily_limit: 20 })
    if (path === '/api/v1/auth/password') {
      const input = await readBody(req)
      if (input.current_password !== (passwords.get(email) || 'synthetic-password')) return json(res, { detail: 'Current password is incorrect.' }, 400)
      passwords.set(email, input.new_password)
      token = ''
      return res.writeHead(204).end()
    }
    if (path === '/api/v1/auth/logout') {
      logoutRequests++
      token = ''
      return res.writeHead(204).end()
    }
    if (path === '/api/v1/jobs/') {
      jobRequests++
      if (rejectJobs) return json(res, { detail: 'Invalid or expired credentials.' }, 401)
      return json(res, [{ id: '00000000-0000-0000-0000-000000000001', title: email.startsWith('first') ? 'First account sample job' : 'Second account sample job', company: 'Synthetic Labs', parsed_data: {} }])
    }
    return json(res, { detail: 'Not found' }, 404)
  }
  const filename = resolve(root, path === '/' ? 'index.html' : path.slice(1))
  if (!filename.startsWith(root + sep)) return res.writeHead(404).end()
  try {
    const content = await readFile(filename)
    const extension = Object.keys(mime).find(ext => filename.endsWith(ext))
    return res.writeHead(200, { 'Content-Type': mime[extension] || 'application/octet-stream' }).end(content)
  } catch { return res.writeHead(404).end() }
})

await new Promise(resolve => server.listen(0, '127.0.0.1', resolve))
let browser
try {
  browser = await chromium.launch({ headless: true, ...(process.env.CHROMIUM_EXECUTABLE ? { executablePath: process.env.CHROMIUM_EXECUTABLE } : {}), args: ['--no-sandbox'] })
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } })
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  const origin = `http://127.0.0.1:${server.address().port}`
  await page.route('**/*', route => new URL(route.request().url()).origin === origin ? route.continue() : route.abort())
  await page.goto(origin)
  await page.getByRole('heading', { name: 'Sign in' }).waitFor()
  assert.equal(jobRequests, 0)
  const login = async (who, password = 'synthetic-password') => {
    await page.getByLabel('Email').fill(who)
    await page.getByLabel('Password').fill(password)
    await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  }
  await login('first@example.com', 'wrong-password')
  await page.getByRole('alert').getByText('Invalid email or password.').waitFor()
  await login('first@example.com')
  await page.getByRole('button', { name: 'Jobs', exact: true }).click()
  await page.getByText('First account sample job', { exact: true }).waitFor()
  assert(jobRequests > 0, 'Jobs API did not receive bearer token.')
  const storage = await page.evaluate(() => JSON.stringify([localStorage, sessionStorage]))
  assert(!storage.includes('synthetic-token-'))
  rejectJobs = true
  await page.getByRole('button', { name: 'Refresh', exact: true }).click()
  await page.getByRole('alert').getByText('Your session has expired. Please sign in again.').waitFor()
  assert.equal(await page.locator('.app-shell').count(), 0)
  rejectJobs = false
  await login('second@example.com')
  await page.getByRole('button', { name: 'Jobs', exact: true }).click()
  await page.getByText('Second account sample job', { exact: true }).waitFor()
  assert.equal(await page.getByText('First account sample job', { exact: true }).count(), 0)
  await page.getByRole('button', { name: 'Account and profile settings' }).click()
  await page.getByLabel('Display name').fill('Second Demo User')
  await page.getByRole('button', { name: 'Save profile' }).click()
  await page.getByText('Profile saved.', { exact: true }).waitFor()
  await page.getByRole('button', { name: 'Security', exact: true }).click()
  await page.getByLabel('Current password').fill('synthetic-password')
  await page.getByLabel('New password', { exact: true }).fill('synthetic-long-replacement-password')
  await page.getByLabel('Confirm new password').fill('synthetic-long-replacement-password')
  await page.getByRole('button', { name: 'Change password' }).click()
  await page.getByRole('alert').getByText('Password changed. Please sign in with your new password.').waitFor()
  assert.equal(await page.locator('.app-shell').count(), 0)
  await login('second@example.com', 'synthetic-long-replacement-password')
  await page.getByRole('button', { name: 'Account and profile settings' }).click()
  assert.equal(await page.getByLabel('Display name').inputValue(), 'Second Demo User')
  await page.getByRole('button', { name: 'Sign out all sessions' }).click()
  await page.getByRole('heading', { name: 'Sign in' }).waitFor()
  await page.waitForFunction(() => document.querySelector('button.auth-primary')?.disabled === false)
  assert.equal(logoutRequests, 1)
  assert.equal(await page.locator('.app-shell').count(), 0)
  await page.setViewportSize({ width: 390, height: 844 })
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth), false)
  assert.deepEqual(errors, [])
  console.log('PASS: real browser mock login, bearer-protected jobs, 401 gate, account isolation, profile update, password change, logout, memory-only tokens, mobile login.')
} finally {
  await browser?.close()
  await new Promise(resolve => server.close(resolve))
}
