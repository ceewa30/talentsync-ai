import assert from 'node:assert/strict'
import { spawn } from 'node:child_process'
import { setTimeout as sleep } from 'node:timers/promises'
import { chromium } from 'playwright'

const env = { ...process.env, VITE_API_BASE_URL: '/api/v1', TALENTSYNC_API_TARGET: 'http://127.0.0.1:8100' }
const mock = spawn('python3', ['qa/mock_api.py'], { stdio: 'inherit' })
const vite = spawn(process.execPath, ['node_modules/vite/bin/vite.js', '--port', '5174', '--strictPort'], { env, stdio: 'inherit' })
let browser
async function awaitServer(url) {
  for (let i = 0; i < 80; i++) {
    if (mock.exitCode != null || vite.exitCode != null) throw new Error('Smoke-test server failed to start; check ports 8100 and 5174.')
    try { if ((await fetch(url)).ok) return } catch { /* wait for service */ }
    await sleep(200)
  }
  throw new Error(`Server unavailable: ${url}`)
}

try {
  await awaitServer('http://127.0.0.1:5174/api/v1/health')
  browser = await chromium.launch({
    ...(process.env.CHROMIUM_EXECUTABLE ? { executablePath: process.env.CHROMIUM_EXECUTABLE } : {}),
    args: ['--no-sandbox'],
  })
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
  const pageErrors = []
  page.on('pageerror', (error) => pageErrors.push(error.message))
  const origin = 'http://127.0.0.1:5174'
  await page.route('**/*', route => new URL(route.request().url()).origin === origin ? route.continue() : route.abort())
  await page.goto(origin)
  await page.getByRole('heading', { name: 'Sign in' }).waitFor()
  await page.getByLabel('Email').fill('demo@example.com')
  await page.getByLabel('Password').fill('synthetic-password-for-smoke-test')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await page.getByRole('button', { name: 'API connected' }).waitFor()
  if (process.env.QA_SCREENSHOTS) await page.screenshot({ path: process.env.QA_SCREENSHOTS + '/overview.png', fullPage: true })
  await page.getByRole('button', { name: 'Resumes', exact: true }).click()
  await page.getByLabel('Choose your resume').setInputFiles({
    name: 'sample.pdf', mimeType: 'application/pdf', buffer: Buffer.from('%PDF-1.4\nSynthetic test file'),
  })
  await page.getByRole('button', { name: 'Upload resume', exact: true }).click()
  await page.getByText('Resume uploaded. Parse it with AI to continue.').waitFor()
  await page.getByRole('button', { name: 'Parse with AI' }).click()
  await page.getByText('Resume parsed successfully.').waitFor()
  await page.getByRole('button', { name: 'Semantic search', exact: true }).click()
  await page.getByRole('button', { name: 'Find jobs for selected resume' }).click()
  await page.getByRole('alert').getByText('Generate the resume embedding first.').waitFor()
  await page.getByRole('button', { name: 'Resumes', exact: true }).click()
  await page.getByRole('button', { name: 'Generate embedding' }).click()
  await page.getByText('Resume embedding saved.').waitFor()
  await page.getByRole('button', { name: 'Jobs', exact: true }).click()
  await page.getByLabel('Job title').fill('Python Developer')
  await page.getByLabel('Company', { exact: true }).fill('Example Labs')
  await page.getByLabel('Location').fill('Remote')
  await page.getByLabel('Job description').fill('Python and FastAPI required; Docker preferred.')
  await page.getByRole('button', { name: 'Save job' }).click()
  await page.getByText('Job saved. Extract its requirements to continue.').waitFor()
  await page.getByRole('button', { name: 'Extract requirements' }).click()
  await page.getByText('Job requirements extracted successfully.').waitFor()
  await page.getByRole('button', { name: 'Generate embedding' }).click()
  await page.getByText('Job embedding saved.').waitFor()
  await page.getByRole('button', { name: 'Resume matching', exact: true }).click()
  await page.getByLabel('Generate AI recommendations').check()
  await page.getByRole('button', { name: 'Analyze match' }).click()
  await page.getByText('Compatibility analysis saved.').waitFor()
  await page.getByText('79.4%', { exact: true }).waitFor()
  await page.getByText('Practice pytest', { exact: true }).waitFor()
  if (process.env.QA_SCREENSHOTS) await page.screenshot({ path: process.env.QA_SCREENSHOTS + '/match.png', fullPage: true })
  await page.getByRole('button', { name: 'Semantic search', exact: true }).click()
  await page.getByLabel('Natural-language search query').fill('Python backend developer')
  await page.getByRole('button', { name: 'Search', exact: true }).click()
  await page.getByText('0.847', { exact: true }).waitFor()
  await page.getByRole('button', { name: 'Find jobs for selected resume' }).click()
  await page.getByRole('button', { name: 'Find jobs for selected resume' }).waitFor()
  await page.getByRole('button', { name: 'Match history', exact: true }).click()
  await page.getByRole('button', { name: 'View', exact: true }).click()
  await page.getByText('79.4%', { exact: true }).waitFor()
  await page.setViewportSize({ width: 390, height: 844 })
  await page.getByRole('button', { name: 'Open navigation' }).click()
  await page.getByRole('button', { name: 'Overview', exact: true }).click()
  await page.getByRole('heading', { name: 'Career workspace' }).waitFor()
  await page.locator('.sidebar').waitFor({ state: 'hidden' })
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth)
  assert.equal(overflow, false, 'Mobile viewport must not horizontally overflow.')
  if (process.env.QA_SCREENSHOTS) await page.screenshot({ path: process.env.QA_SCREENSHOTS + '/mobile.png', fullPage: true })
  await page.getByRole('button', { name: 'Account and profile settings' }).click()
  await page.getByRole('button', { name: 'Sign out all sessions' }).click()
  await page.getByRole('heading', { name: 'Sign in' }).waitFor()
  assert.equal(await page.locator('.app-shell').count(), 0)
  assert.deepEqual(pageErrors, [])
  console.log('PASS: mock login/logout, upload, resume parsing, embedding, job creation/parsing, matching with recommendations, semantic search, resume search, history, and mobile layout.')
} finally {
  await browser?.close()
  vite.kill()
  mock.kill()
}
