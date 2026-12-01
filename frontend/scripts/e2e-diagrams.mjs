// Real browser + FastAPI + PostgreSQL + SMTP test inbox. Synthetic GitHub only.
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import { chromium } from '@playwright/test'

const origin = 'http://127.0.0.1:8150'
const root = new URL('../../var/diagrams-integrated/', import.meta.url)
await fs.mkdir(root, { recursive: true })
const browser = await chromium.launch({ executablePath: process.env.SMARTREGRESSION_TEST_CHROMIUM, headless: true })
const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, acceptDownloads: true })
const page = await context.newPage()
const errors = []
page.on('pageerror', error => errors.push(error.message))
const identity = `diagram_${Date.now()}@example.com`, password = 'Synthetic diagram password 2026!'
const results = []

try {
  await page.goto(origin + '/register')
  await page.getByLabel('Tên hiển thị', { exact: true }).fill('Diagram integration fixture')
  await page.getByLabel('Email', { exact: true }).fill(identity)
  await page.getByLabel('Mật khẩu', { exact: true }).fill(password)
  await page.getByLabel('Nhập lại mật khẩu', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Tạo tài khoản', exact: true }).click()
  await page.waitForURL('**/check-email')
  const mail = await context.request.get(`${origin}/__test__/mail?email=${identity}`, { headers: { 'X-Test-Inbox': 'synthetic-e2e-only' } })
  const link = (await mail.json()).messages.findLast(item => item.body.includes('/verify-email#token=')).body.trim()
  assert(link.startsWith(origin + '/verify-email#token='))
  await page.goto(link)
  await page.getByRole('button', { name: 'Xác nhận email', exact: true }).click()
  await page.getByText('Email đã được xác thực.', { exact: false }).waitFor()
  await page.goto(origin + '/login')
  await page.getByLabel('Email', { exact: true }).fill(identity)
  await page.getByLabel('Mật khẩu', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click()
  await page.waitForURL('**/app')
  results.push('Real signup, SMTP inbox confirmation and server session login')

  // Create through the application's real session/CSRF boundary, then exercise UI.
  const token = (await (await context.request.get(origin + '/api/v1/auth/csrf')).json()).token
  const headers = { Origin: origin, 'X-CSRF-Token': token }
  const created = await context.request.post(origin + '/api/v1/projects', { headers, data: { title: 'Synthetic diagram integration', repository_url: 'https://github.com/owner/repo', description: 'Explicit synthetic GitHub fixture' } })
  assert.equal(created.status(), 201)
  const project = (await created.json()).id
  const commit = 'b'.repeat(40)
  const explorer = `${origin}/app/projects/${project}/explorer?commit=${commit}`
  await page.goto(explorer)
  await page.getByRole('heading', { name: 'Cấu trúc repository', exact: true }).waitFor()
  assert.equal(await page.getByText('Archify layout', { exact: true }).count(), 1)
  const before = await context.request.get(`${origin}/api/v1/projects/${project}/snapshots/${commit}/graph`)
  assert.equal(before.status(), 409, 'Tree viewing must not materialize source')
  results.push('Structure from Git metadata before any source snapshot exists')

  await page.getByRole('button', { name: 'Kiến trúc Tổng quan module và luồng quan hệ' }).click()
  await page.getByRole('button', { name: 'Chuẩn bị phân tích', exact: true }).click()
  await page.getByRole('heading', { name: 'Kiến trúc module', exact: true }).waitFor({ timeout: 60000 })
  await page.getByRole('button', { name: 'Khám phá từng bước →' }).click()
  await page.getByRole('button', { name: 'Xem bằng chứng', exact: true }).click()
  await page.getByRole('button', { name: 'Xem mã nguồn / bằng chứng', exact: true }).click()
  await page.locator('.sr-source').waitFor()
  assert((await page.locator('.sr-source').textContent()).length > 0)
  results.push('Real parser, persisted snapshot, architecture layout, walkthrough and source evidence')

  await page.getByRole('button', { name: 'Phụ thuộc Imports, lời gọi và ảnh hưởng tiềm năng' }).click()
  await page.getByRole('heading', { name: 'Quan hệ phụ thuộc', exact: true }).waitFor()
  await page.getByText('Xuất sơ đồ', { exact: true }).click()
  const downloaded = page.waitForEvent('download')
  await page.getByRole('button', { name: 'JSON', exact: true }).click()
  const download = await downloaded
  const target = new URL('dependencies.json', root)
  await download.saveAs(target.pathname.replace(/^\/(\w:)/, '$1'))
  const report = JSON.parse(await fs.readFile(target, 'utf8'))
  assert.equal(report.diagram.commit, commit)
  assert.equal(report.diagram.mode, 'dependencies')
  assert.equal(report.diagram.layout_engine, 'archify')
  await page.reload()
  await page.getByRole('heading', { name: 'Quan hệ phụ thuộc', exact: true }).waitFor()
  results.push('Dependency graph, JSON provenance and reload from PostgreSQL cache')

  const guest = await browser.newContext()
  assert.equal((await guest.request.post(`${origin}/api/v1/projects/${project}/diagrams/${commit}`, { headers: { Origin: origin }, data: { mode: 'structure' } })).status(), 403)
  await guest.close()
  const other = await browser.newContext()
  const otherEmail = `diagram_other_${Date.now()}@example.com`
  let otherToken = (await (await other.request.get(origin + '/api/v1/auth/csrf')).json()).token
  const otherHeaders = () => ({ Origin: origin, 'X-CSRF-Token': otherToken })
  assert.equal((await other.request.post(origin + '/api/v1/auth/register', { headers: otherHeaders(), data: { email: otherEmail, password, display_name: 'Synthetic second owner' } })).status(), 202)
  const otherMail = await other.request.get(`${origin}/__test__/mail?email=${otherEmail}`, { headers: { 'X-Test-Inbox': 'synthetic-e2e-only' } })
  const otherLink = (await otherMail.json()).messages.findLast(item => item.body.includes('/verify-email#token=')).body.trim()
  const verifyToken = new URL(otherLink).hash.slice('#token='.length)
  assert.equal((await other.request.post(origin + '/api/v1/auth/verify-email', { headers: otherHeaders(), data: { token: verifyToken } })).status(), 200)
  assert.equal((await other.request.post(origin + '/api/v1/auth/login', { headers: otherHeaders(), data: { email: otherEmail, password } })).status(), 200)
  otherToken = (await (await other.request.get(origin + '/api/v1/auth/csrf')).json()).token
  assert.equal((await other.request.post(`${origin}/api/v1/projects/${project}/diagrams/${commit}`, { headers: otherHeaders(), data: { mode: 'structure' } })).status(), 404)
  assert.equal((await other.request.get(`${origin}/api/v1/projects/${project}/diagrams/${commit}/state/structure`)).status(), 404)
  await other.close()
  results.push('Independent verified account denied diagram/cache/view-state access; guest CSRF denied')
  await page.screenshot({ path: new URL('real-api-desktop.png', root).pathname.replace(/^\/(\w:)/, '$1'), fullPage: true })
  assert.deepEqual(errors, [])
  await fs.writeFile(new URL('result.json', root), JSON.stringify({ passed: true, results, page_errors: errors, scope: 'Real local API/DB/SMTP; synthetic GitHub; no Gemini calls' }, null, 2))
  console.log(JSON.stringify({ passed: true, checks: results.length, evidence: 'var/diagrams-integrated/result.json' }))
} catch (error) {
  await fs.writeFile(new URL('result.json', root), JSON.stringify({ passed: false, results, error: error.message, page_errors: errors }, null, 2))
  throw error
} finally { await browser.close() }
