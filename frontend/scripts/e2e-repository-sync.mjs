// Real browser/session/PostgreSQL/SMTP; synthetic GitHub commits, no provider calls.
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { chromium } from '@playwright/test'

const origin = 'http://127.0.0.1:8150', base = 'a'.repeat(40), target = 'b'.repeat(40)
const output = new URL('../../var/repo-sync-20261201/integrated/', import.meta.url)
const headers = { 'X-Test-Inbox': 'synthetic-e2e-only' }
await fs.mkdir(output, { recursive: true })
const browser = await chromium.launch({ executablePath: process.env.SMARTREGRESSION_TEST_CHROMIUM, headless: true })
const errors = [], results = []
const wait = async action => {
  for (let attempt = 0; attempt < 60; attempt++) {
    const value = await action()
    if (value) return value
    await new Promise(resolve => setTimeout(resolve, 1000))
  }
  throw new Error('Synthetic repository sync did not complete within 60 seconds')
}
async function account(round) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 } })
  const page = await context.newPage()
  page.on('pageerror', error => errors.push(error.message))
  const email = `sync_${Date.now()}_${round}@example.com`, password = 'Synthetic sync password 2026!'
  await page.goto(origin + '/register')
  await page.getByLabel('Tên hiển thị', { exact: true }).fill('Synthetic repository sync')
  await page.getByLabel('Email', { exact: true }).fill(email)
  await page.getByLabel('Mật khẩu', { exact: true }).fill(password)
  await page.getByLabel('Nhập lại mật khẩu', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Tạo tài khoản', exact: true }).click()
  await page.waitForURL('**/check-email')
  const inbox = await (await context.request.get(`${origin}/__test__/mail?email=${email}`, { headers })).json()
  const link = inbox.messages.findLast(item => item.body.includes('/verify-email#token=')).body.trim()
  assert(link.startsWith(origin + '/verify-email#token='))
  await page.goto(link)
  await page.getByRole('button', { name: 'Xác nhận email', exact: true }).click()
  await page.getByText('Email đã được xác thực.', { exact: false }).waitFor()
  await page.goto(origin + '/login')
  await page.getByLabel('Email', { exact: true }).fill(email)
  await page.getByLabel('Mật khẩu', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click()
  await page.waitForURL('**/app')
  return { context, page }
}
let first
try {
  for (let round = 1; round <= 2; round++) {
    const { context, page } = await account(round)
    assert.equal((await context.request.post(`${origin}/__test__/repository-head?commit=${base}`, { headers })).status(), 200)
    // Existing fixture projects share the public cache. Wait for the worker to
    // refresh it before creating another owner-scoped project in rehearsal two.
    if (first) await wait(async () => {
      const state = await (await first.context.request.get(`${origin}/api/v1/projects/${first.id}/repository-sync`)).json()
      return state.repository.commits[0].sha === base
    })
    await page.goto(origin + '/app/projects?create=1')
    await page.getByLabel('Tên dự án', { exact: true }).fill(`Sync rehearsal ${round}`)
    await page.getByLabel('URL repo GitHub public', { exact: true }).fill('https://github.com/owner/repo')
    await page.getByRole('button', { name: 'Tạo dự án', exact: true }).click()
    await page.waitForURL(/\/app\/projects\/[0-9a-f-]{36}$/)
    const id = new URL(page.url()).pathname.split('/').at(-1), api = `${origin}/api/v1/projects/${id}`
    await page.locator('.repo-semantic').waitFor({ timeout: 60000 })
    const read = async path => (await context.request.get(api + path)).json()
    const initial = await read('/architecture')
    assert.equal(initial.artifact.commit, base)
    await wait(async () => (await read('/repository-sync')).prepared_commit === base)
    const counts = await (await context.request.get(`${origin}/__test__/repository-counts`, { headers })).json()
    await context.request.post(`${origin}/__test__/repository-head?commit=${target}`, { headers })
    const synced = await wait(async () => {
      const value = await read('/repository-sync')
      return value.repository?.commits[0]?.sha === target && value
    })
    assert(synced.worker_available)
    const after = await (await context.request.get(`${origin}/__test__/repository-counts`, { headers })).json()
    assert(after.metadata_calls > counts.metadata_calls)
    assert.equal(after.web_repository_jobs, counts.web_repository_jobs)
    assert.equal(after.web_ai_requests, counts.web_ai_requests)
    await page.reload()
    await page.getByText('Repo có phiên bản chưa được đọc', { exact: true }).waitFor()
    const current = await read('/architecture')
    assert.equal(current.artifact.commit, base)
    assert.equal(current.current_commit, target)
    assert(current.update_available)
    const badCsrf = await context.request.post(api + '/repository-sync/check', { headers: { Origin: origin }, data: {} })
    assert.equal(badCsrf.status(), 403)
    const csrf = await (await context.request.get(origin + '/api/v1/auth/csrf')).json()
    const duplicate = await context.request.post(api + '/repository-sync/check', { headers: { Origin: origin, 'X-CSRF-Token': csrf.token }, data: {} })
    assert.equal(duplicate.status(), 200)
    assert.equal((await duplicate.json()).check.id, synced.check.id)
    await page.getByRole('button', { name: 'Đọc phiên bản mới', exact: true }).first().click()
    await wait(async () => (await read('/repository-sync')).prepared_commit === target)
    await page.reload()
    await page.locator('.repo-semantic').waitFor()
    assert.equal((await read('/architecture')).artifact.commit, target)
    const historical = await read(`/architecture?commit=${base}`)
    assert.equal(historical.artifact.commit, base)
    const final = await (await context.request.get(`${origin}/__test__/repository-counts`, { headers })).json()
    assert.equal(final.web_ai_requests, counts.web_ai_requests)
    assert.equal(final.web_repository_jobs, counts.web_repository_jobs + 1)
    if (first) {
      assert.equal((await context.request.get(`${origin}/api/v1/projects/${first.id}/repository-sync`)).status(), 404)
      assert.equal((await context.request.get(`${origin}/api/v1/projects/${first.id}/repository`)).status(), 404)
      await first.context.close()
    }
    await page.screenshot({ path: fileURLToPath(new URL(`rehearsal-${round}.png`, output)), fullPage: true })
    results.push({ round, passed: true, scope: 'real browser/PostgreSQL/session/SMTP; synthetic GitHub; zero AI', checks: ['background-metadata-worker', 'no-auto-source', 'no-auto-AI', 'saved-architecture-pinned', 'explicit-read', 'historical-artifact', 'manual-deduplication', 'CSRF', ...(first ? ['cross-owner-404'] : [])] })
    first = { context, id }
  }
  assert.deepEqual(errors, [])
} finally {
  await browser.close()
  await fs.writeFile(new URL('result.json', output), JSON.stringify({ passed: results.length === 2 && errors.length === 0, results, page_errors: errors }, null, 2))
}
console.log(JSON.stringify({ passed: true, rounds: results.length, page_errors: errors.length, live_AI: false }))
