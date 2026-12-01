import { test, expect } from '@playwright/test'
import fs from 'node:fs/promises'

const id = '11111111-1111-4111-8111-111111111111', sha = 'b'.repeat(40), next = 'c'.repeat(40), checkId = '22222222-2222-4222-8222-222222222222'
const artifact = JSON.parse(await fs.readFile(new URL('./fixtures/repository-upgrade.json', import.meta.url), 'utf8')).artifact
const path = `/app/projects/${id}`
async function fixture(page, { cold = false, limited = false, archived = false } = {}) {
  const calls = []
  let current = sha, pending = cold, checked = false
  const overview = () => ({ repository_url: 'https://github.com/example/repo', full_name: 'example/repo', default_branch: 'main', commits: [current, ...Array.from({ length: 9 }, (_, i) => String(i).repeat(40))].map((sha, i) => ({ sha, message: `Bản cập nhật ${i}`, date: '2026-12-01T00:00:00Z', parents: [] })) })
  const status = () => ({ repository: pending ? null : overview(), cache_status: pending ? 'empty' : 'fresh', check: checked ? { id: checkId, status: 'completed', created_at: new Date().toISOString() } : null, automatic: true, paused: archived, token_configured: true, prepared_commit: sha, read_job: null, last_success_at: pending ? null : new Date().toISOString(), next_check_at: null, retry_at: limited ? new Date(Date.now() + 120000).toISOString() : null, error_code: limited ? 'github_rate_limit' : null })
  await page.route('**/api/v1/**', async route => {
    const req = route.request(), p = new URL(req.url()).pathname.replace('/api/v1', '')
    calls.push({ p, method: req.method(), body: req.method() === 'POST' ? req.postDataJSON() : null })
    const send = (json, code = 200) => route.fulfill({ json, status: code })
    if (p === '/auth/me') return send({ id, email: 'fixture@example.com', display_name: 'Sync fixture', verified: true })
    if (p === '/auth/csrf') return send({ token: 'synthetic-csrf' })
    if (p === '/capabilities') return send({ local_demo: false })
    if (p === '/chatbot/guide') return send({ introduction: 'Fixture', topics: [], limitations: [] })
    if (p === `/projects/${id}`) return send({ id, title: 'Đồng bộ repo', repository_url: 'https://github.com/example/repo', description: '', archived, version: 1 })
    if (p.endsWith('/repository-sync/check')) { checked = true; pending = false; current = next; return send(status(), 202) }
    if (p.endsWith('/repository-sync')) return send(status())
    if (p.endsWith('/repository')) return send(overview())
    if (p.endsWith('/architecture')) return send({ artifact, current_commit: current, default_branch: 'main', update_available: current !== sha, active_job: null })
    if (p.endsWith('/analysis-jobs')) return send({ id: checkId, project_id: id, operation: 'index', commit: req.postDataJSON().commit, base: null, status: 'queued', phase: 'Đang đọc', processed: 0, total: 5 }, 202)
    return send({ code: 'fixture_not_found' }, 404)
  })
  return calls
}

test('cached metadata is shared by tabs and checking does not index or call AI', async ({ page }) => {
  const calls = await fixture(page)
  await page.goto(path)
  await expect(page.getByRole('region', { name: 'Phiên bản và đồng bộ GitHub' })).toBeVisible()
  await page.getByRole('button', { name: 'Kiểm tra phiên bản mới', exact: true }).click()
  await expect(page.getByText('Repo có phiên bản chưa được đọc', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Thay đổi & ảnh hưởng', exact: true }).click()
  await expect(page.getByLabel('10 phiên bản gần nhất')).toHaveValue(next)
  expect(calls.filter(c => c.method === 'POST' && c.p.endsWith('/repository-sync/check'))).toHaveLength(1)
  expect(calls.filter(c => c.method === 'POST' && !c.p.endsWith('/repository-sync/check'))).toHaveLength(0)
  expect(calls.filter(c => c.p.endsWith('/repository'))).toHaveLength(0)
})

test('latest source is read only after a separate explicit action and remains SHA pinned', async ({ page }) => {
  const calls = await fixture(page)
  await page.goto(path + `?mode=dependencies&commit=${sha}`)
  await page.getByRole('button', { name: 'Kiểm tra phiên bản mới', exact: true }).click()
  await expect(page.getByLabel('10 phiên bản gần nhất')).toHaveValue(sha)
  await page.getByRole('button', { name: 'Đọc phiên bản mới', exact: true }).first().click()
  await expect(page.getByLabel('10 phiên bản gần nhất')).toHaveValue(next)
  const reads = calls.filter(c => c.method === 'POST' && c.p.endsWith('/analysis-jobs'))
  expect(reads).toHaveLength(1); expect(reads[0].body.commit).toBe(next)
  expect(calls.some(c => c.p.includes('/generations'))).toBe(false)
})

test('cold metadata coalesces initial check without creating source analysis', async ({ page }) => {
  const calls = await fixture(page, { cold: true })
  await page.goto(path)
  await expect(page.getByText('Repo có phiên bản chưa được đọc', { exact: true })).toBeVisible()
  expect(calls.filter(c => c.method === 'POST' && c.p.endsWith('/repository-sync/check'))).toHaveLength(1)
  expect(calls.some(c => c.method === 'POST' && c.p.endsWith('/analysis-jobs'))).toBe(false)
})

test('rate limit retains saved architecture and disables manual checks until retry time', async ({ page }) => {
  const calls = await fixture(page, { limited: true })
  await page.goto(path)
  await expect(page.locator('.repo-semantic')).toBeVisible()
  await expect(page.getByRole('button', { name: /Kiểm tra lại sau/ })).toBeDisabled()
  await expect(page.locator('.repository-sync')).toContainText('Dữ liệu đã lưu vẫn được giữ')
  expect(calls.some(c => c.method === 'POST')).toBe(false)
})

test('archived project cannot check or read a new version', async ({ page }) => {
  const calls = await fixture(page, { archived: true })
  await page.goto(path)
  await expect(page.getByRole('button', { name: 'Kiểm tra phiên bản mới', exact: true })).toBeDisabled()
  expect(calls.some(c => c.method === 'POST')).toBe(false)
})

test('sync controls reflow with keyboard and narrow screens', async ({ page }) => {
  await fixture(page)
  await page.goto(path)
  const button = page.getByRole('button', { name: 'Kiểm tra phiên bản mới', exact: true })
  await button.focus(); await expect(button).toBeFocused()
  for (const width of [1440, 768, 390]) {
    await page.setViewportSize({ width, height: 1000 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true)
  }
})
