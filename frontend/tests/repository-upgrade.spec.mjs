import { test, expect, chromium } from '@playwright/test'
import fs from 'node:fs/promises'
import { fileURLToPath } from 'node:url'

const fixtures = JSON.parse(await fs.readFile(new URL('./fixtures/repository-upgrade.json', import.meta.url), 'utf8'))
const id = '11111111-1111-4111-8111-111111111111', sha = 'b'.repeat(40), base = 'a'.repeat(40), jobId = '22222222-2222-4222-8222-222222222222'
const url = `/app/projects/${id}`
async function fixture(page, { initial = false, delayed = false, invalid = false, aiFailure = false, interrupted = false, archived = false } = {}) {
  const calls = [], artifact = structuredClone(fixtures.artifact)
  let ready = !(initial || interrupted), generated = false, aiRequested = false, resumed = false
  const job = { id: jobId, project_id: id, operation: initial ? 'index' : 'changes', commit: sha, base: initial ? null : base, status: 'completed', phase: 'Đã đọc dự án', processed: 3, total: 3, error_code: null, result: { available: true } }
  const ai = () => ({ id: jobId, run_id: null, status: generated || aiFailure ? aiFailure ? 'failed' : 'completed' : 'queued', action: 'architecture', created_at: '2026-12-01T03:00:00Z', finished_at: null, result: aiFailure ? { status: 'failed', error_code: 'provider_unavailable' } : null })
  await page.route('**/api/v1/**', async route => {
    const req = route.request(), p = new URL(req.url()).pathname.replace('/api/v1', '')
    calls.push({ path: p, method: req.method(), body: req.method() === 'POST' ? req.postDataJSON() : null })
    const send = (json, status = 200) => route.fulfill({ json, status })
    if (p === '/auth/me') return send({ id, display_name: 'Người kiểm thử tổng hợp', email: 'fixture@example.com', verified: true })
    if (p === '/auth/csrf') return send({ token: 'synthetic' })
    if (p === '/capabilities') return send({ local_demo: false })
    if (p === '/chatbot/guide') return send({ introduction: 'Fixture tổng hợp', topics: [], limitations: [] })
    if (p === '/projects') return send({ items: [], next_cursor: null })
    if (p === `/projects/${id}`) return send({ id, title: 'Dự án minh họa', description: 'Dữ liệu kiểm thử tổng hợp', repository_url: 'https://github.com/example/repo', version: 1, archived, deleted: false, repository_locked: true })
    if (p.endsWith('/repository')) return send({ schema_version: '1.0.0', repository_url: 'https://github.com/example/repo', full_name: 'example/repo', default_branch: 'main', commits: [sha, ...Array.from({ length: 9 }, (_, i) => String(i + 1).repeat(40))].map((sha, i) => ({ sha, message: `Bản cập nhật ${i + 1}`, date: '2026-12-01T03:00:00Z', parents: [base] })) })
    if (p.endsWith('/architecture')) return send({ artifact: ready ? { ...artifact, origin: generated ? 'gemini' : 'static', model: generated ? 'synthetic-provider' : null } : null, current_commit: sha, default_branch: 'main', update_available: false, active_job: ready ? null : { ...job, status: interrupted && !resumed ? 'interrupted' : job.status } })
    if (p.endsWith('/architecture/context-preview')) return send(fixtures.preview)
    if (p.endsWith('/architecture/generations')) { aiRequested = true; return send(ai(), 202) }
    if (p.includes('/architecture/generations/')) { generated = !aiFailure; return send(ai()) }
    if (p.endsWith('/analysis-jobs') && req.method() === 'GET') return send({ items: [job], next_cursor: null })
    if (p.endsWith('/analysis-jobs')) {
      if (delayed) await new Promise(resolve => setTimeout(resolve, 600))
      return send({ ...job, operation: req.postDataJSON().operation, status: 'queued' }, 202)
    }
    if (p.includes('/analysis-jobs/') && p.endsWith('/impact')) return send(invalid ? { ...fixtures.impact, target: 'c'.repeat(40) } : fixtures.impact)
    if (p.includes('/analysis-jobs/') && p.endsWith('/resume')) { resumed = true; ready = true; await new Promise(resolve => setTimeout(resolve, 200)); return send({ ...job, status: 'queued' }, 202) }
    if (p.includes('/analysis-jobs/')) { if (interrupted && !resumed) return send({ ...job, status: 'interrupted' }); ready = true; return send(job) }
    if (p.endsWith('/source')) return send({ commit: sha, path: 'app.py', line_start: 1, line_end: 2, content: 'def handle(request):\n    return storage.read()' })
    if (p.includes('/diagrams/')) return send(fixtures.impact.diagram)
    return send({ code: 'synthetic_not_found' }, 404)
  })
  return { calls, get aiRequested() { return aiRequested } }
}

test('architecture opens without commit selector and uses human roles with evidence', async ({ page }) => {
  const state = await fixture(page)
  await page.goto(url)
  await expect(page.getByRole('heading', { name: 'Kiến trúc dự án', exact: true })).toBeVisible()
  await expect(page.getByLabel('10 phiên bản gần nhất')).toHaveCount(0)
  await page.locator('.repo-role-details').getByRole('button', { name: 'Xử lý yêu cầu', exact: true }).focus()
  await page.keyboard.press('Enter')
  await expect(page.locator('.repo-role-details')).toContainText('Đọc dữ liệu rồi trả kết quả')
  await page.getByRole('button', { name: 'Mở bằng chứng', exact: true }).click()
  await expect(page.locator('.repo-evidence pre')).toContainText('storage.read')
  expect(state.aiRequested).toBe(false)
})

test('AI failure retains static overview and never retries generation automatically', async ({ page }) => {
  const state = await fixture(page, { aiFailure: true })
  await page.goto(url)
  await page.getByRole('button', { name: 'Xem dữ liệu trước khi gửi' }).click()
  await page.getByLabel('Tôi đồng ý gửi thông tin dự án và bằng chứng đã hiển thị.').check()
  await page.getByLabel('Tôi đồng ý gửi các trích đoạn nội dung ở trên cho trợ lý.').check()
  await page.getByRole('button', { name: 'Tạo sơ đồ kiến trúc bằng AI' }).click()
  await expect(page.getByText(/AI chưa tạo được kết quả/)).toBeVisible()
  await expect(page.locator('.repo-semantic')).toBeVisible()
  expect(state.calls.filter(c => c.path.endsWith('/architecture/generations') && c.method === 'POST')).toHaveLength(1)
})

test('interrupted preparation reloads its checkpoint and resumes without a duplicate job', async ({ page }) => {
  const state = await fixture(page, { interrupted: true })
  await page.goto(url)
  await expect(page.getByRole('button', { name: 'Tiếp tục đọc', exact: true })).toBeVisible()
  await page.reload()
  await page.getByRole('button', { name: 'Tiếp tục đọc', exact: true }).click()
  await expect(page.locator('.repo-semantic')).toBeVisible()
  expect(state.calls.filter(c => c.method === 'POST' && c.path.endsWith('/resume'))).toHaveLength(1)
  expect(state.calls.filter(c => c.method === 'POST' && c.path.endsWith('/analysis-jobs'))).toHaveLength(0)
})

test('archived architecture cannot create an index or request AI', async ({ page }) => {
  const state = await fixture(page, { archived: true })
  await page.goto(url)
  await expect(page.locator('.repo-semantic')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Xem dữ liệu trước khi gửi' })).toBeDisabled()
  expect(state.calls.filter(c => c.method === 'POST' && c.path.endsWith('/analysis-jobs'))).toHaveLength(0)
})

test('impact relationships have keyboard evidence and distinguish indirect paths', async ({ page }) => {
  await fixture(page)
  await page.goto(url + '?mode=dependencies&commit=' + sha)
  await page.getByRole('button', { name: 'Xem thay đổi và ảnh hưởng' }).click()
  const diagram = page.locator('.repo-impact-diagram')
  await diagram.getByText('Danh sách quan hệ — dùng bàn phím', { exact: true }).click()
  await diagram.getByRole('list').getByRole('button').first().focus()
  await page.keyboard.press('Enter')
  await expect(diagram.locator('.repo-impact-reason')).toContainText('có thể cần kiểm tra lại')
  await expect(diagram.locator('.repo-impact-reason').getByRole('button', { name: 'Mở bằng chứng' })).toBeVisible()
  await expect(diagram).toContainText('Nét liền: trực tiếp; nét đứt: qua nhiều bước')
})

test('leaving advanced comparison clears the saved pair before reload', async ({ page }) => {
  await fixture(page)
  await page.goto(url + `?mode=dependencies&commit=${sha}&base=${base}&job=${jobId}`)
  await expect(page.locator('.repo-change-list')).toBeVisible()
  await page.getByText('Chọn mốc so sánh khác', { exact: true }).click()
  await expect(page).not.toHaveURL(/base=/)
  await expect(page).not.toHaveURL(/job=/)
  await page.reload()
  await expect(page.locator('.repo-change-list')).toHaveCount(0)
  await expect(page.getByLabel('Phiên bản trước', { exact: true })).not.toBeVisible()
})

test('native browser 200 percent zoom keeps diagram list and navigation usable', async () => {
  test.setTimeout(60000)
  const profile = new URL(`../../var/ux-upgrade/zoom-profile-${Date.now()}/`, import.meta.url)
  await fs.mkdir(new URL('Default/', profile), { recursive: true })
  await fs.writeFile(new URL('Default/Preferences', profile), JSON.stringify({ partition: { default_zoom_level: Math.log(2) / Math.log(1.2) } }))
  const context = await chromium.launchPersistentContext(fileURLToPath(profile), {
    executablePath: process.env.SMARTREGRESSION_TEST_CHROMIUM, headless: true, viewport: null,
    args: ['--window-size=1440,1000'],
  })
  try {
    const page = context.pages()[0]
    await page.goto('chrome://settings/appearance', { waitUntil: 'domcontentloaded', timeout: 10000 })
    await page.waitForFunction(() => typeof globalThis.chrome.settingsPrivate?.setDefaultZoom === 'function', null, { timeout: 10000 })
    await page.evaluate(() => { globalThis.chrome.settingsPrivate.setDefaultZoom(2); return true })
    await fixture(page)
    await page.goto(`http://127.0.0.1:${process.env.SMARTREGRESSION_TEST_PORT ?? '5173'}` + url)
    await expect(page.locator('.repo-semantic')).toBeVisible()
    const metrics = await page.evaluate(() => ({ outer: outerWidth, inner: innerWidth, dpr: devicePixelRatio, overflow: document.documentElement.scrollWidth > innerWidth + 1 }))
    await fs.writeFile(new URL('../../var/ux-upgrade/browser/zoom-metrics.json', import.meta.url), JSON.stringify(metrics))
    expect(metrics.dpr).toBeCloseTo(2, 1)
    expect(metrics.outer / metrics.inner).toBeGreaterThan(1.9)
    expect(metrics.overflow).toBe(false)
    await page.locator('.repo-role-details').getByRole('button', { name: 'Xử lý yêu cầu', exact: true }).focus()
    await page.keyboard.press('Enter')
    await expect(page.getByRole('button', { name: 'Mở bằng chứng', exact: true })).toBeVisible()
    // Native zoom + fullPage screenshot changes Chrome's emulated layout metrics.
    // Capture the native surface instead, preserving the measured 200% zoom.
    const cdp = await context.newCDPSession(page)
    const screenshot = await cdp.send('Page.captureScreenshot', { format: 'png', fromSurface: true, captureBeyondViewport: false })
    await fs.writeFile(new URL('../../var/ux-upgrade/browser/native-zoom200.png', import.meta.url), Buffer.from(screenshot.data, 'base64'))
    await cdp.detach()
    await page.unrouteAll({ behavior: 'wait' })
    await page.close()
  } finally {
    // Persistent Chrome may wait for internal settings/background pages on shutdown.
    // Close this isolated browser explicitly; never touch a personal Chrome process.
    const native = context.browser()
    if (native?.isConnected()) {
      const shutdown = await native.newBrowserCDPSession()
      await shutdown.send('Browser.close').catch(() => undefined)
    }
    await context.close().catch(error => { if (!/Target page, context or browser has been closed/.test(error.message)) throw error })
  }
})

test('all ten recent commits are visible and changes default to actual parent on backend', async ({ page }) => {
  const state = await fixture(page)
  await page.goto(url + '?mode=dependencies&commit=' + sha)
  await expect(page.getByLabel('10 phiên bản gần nhất')).toBeVisible()
  expect(await page.getByLabel('10 phiên bản gần nhất').locator('option').count()).toBe(10)
  await page.getByRole('button', { name: 'Xem thay đổi và ảnh hưởng', exact: true }).click()
  await expect(page.locator('.repo-change-list')).toContainText('c.py')
  await expect(page.locator('.repo-impact-stats')).toContainText('có thể ảnh hưởng trực tiếp')
  await page.locator('.repo-change-list').getByRole('button', { name: /c.py/ }).click()
  await expect(page.locator('.repo-change-grid')).toContainText('b.py')
  await expect(page.locator('.repo-change-grid')).toContainText('c.py → b.py → a.py')
  const request = state.calls.find(call => call.path.endsWith('/analysis-jobs') && call.method === 'POST')
  expect(request.body.commit).toBe(sha); expect(request.body.base).toBeUndefined()
})

test('AI requires separate metadata and excerpt consent and saved output reopens without generation', async ({ page }) => {
  const state = await fixture(page)
  await page.goto(url)
  await page.getByRole('button', { name: 'Xem dữ liệu trước khi gửi' }).click()
  await expect(page.getByRole('button', { name: 'Tạo sơ đồ kiến trúc bằng AI' })).toBeDisabled()
  await page.getByLabel('Tôi đồng ý gửi thông tin dự án và bằng chứng đã hiển thị.').check()
  await expect(page.getByRole('button', { name: 'Tạo sơ đồ kiến trúc bằng AI' })).toBeDisabled()
  await page.getByLabel('Tôi đồng ý gửi các trích đoạn nội dung ở trên cho trợ lý.').check()
  await page.getByRole('button', { name: 'Tạo sơ đồ kiến trúc bằng AI' }).click()
  await expect(page.getByRole('heading', { name: 'Giải thích bằng AI đã lưu' })).toBeVisible({ timeout: 12000 })
  await page.reload()
  await expect(page.getByRole('heading', { name: 'Giải thích bằng AI đã lưu' })).toBeVisible()
  expect(state.calls.filter(call => call.path.endsWith('/architecture/generations') && call.method === 'POST')).toHaveLength(1)
})

test('wrong-commit result is rejected and changing selection hides old result', async ({ page }) => {
  await fixture(page, { invalid: true })
  await page.goto(url + '?mode=dependencies&commit=' + sha)
  await page.getByRole('button', { name: 'Xem thay đổi và ảnh hưởng' }).click()
  await expect(page.getByText('Kết quả không khớp phiên bản đã chọn.', { exact: true })).toBeVisible()
  await expect(page.locator('.repo-change-list')).toHaveCount(0)
  await page.getByLabel('10 phiên bản gần nhất').selectOption('1'.repeat(40))
  await expect(page.locator('.repo-impact-stats')).toHaveCount(0)
})

test('change impact displays diff, AST changed symbols, filters, honest empty state and unresolved clues', async ({ page }) => {
  const richImpact = structuredClone(fixtures.impact)
  richImpact.source_roots = ['backend/src']
  richImpact.changes = [
    {
      path: 'backend/src/pkg/retention.py',
      change: 'modified',
      added_lines: 3,
      removed_lines: 1,
      changed_symbols: [{ name: 'prune_expired', kind: 'function', change: 'modified', line_start: 10, line_end: 18 }],
      diff_excerpt: ['@@ -10,2 +10,4 @@', '-def prune_expired():', '+def prune_expired(days=30):', '+    return days'],
      diff_truncated: false,
      direct_dependents: ['backend/tests/test_retention.py'],
      indirect_dependents: [],
      direct_impact_count: 1,
      indirect_impact_count: 0,
    },
    {
      path: 'docs/notes.md',
      change: 'added',
      added_lines: 2,
      removed_lines: 0,
      changed_symbols: [],
      diff_excerpt: ['@@ -0,0 +1,2 @@', '+# Notes', '+Updated'],
      diff_truncated: false,
      direct_dependents: [],
      indirect_dependents: [],
      direct_impact_count: 0,
      indirect_impact_count: 0,
    },
  ]
  richImpact.impact.changed = ['backend/src/pkg/retention.py', 'docs/notes.md']
  richImpact.impact.direct = ['backend/tests/test_retention.py']
  richImpact.impact.indirect = []
  richImpact.impact.paths = {
    'backend/src/pkg/retention.py': ['backend/src/pkg/retention.py'],
    'backend/tests/test_retention.py': ['backend/src/pkg/retention.py', 'backend/tests/test_retention.py'],
  }
  richImpact.impact.coverage.unsupported_files = ['docs/notes.md']
  richImpact.unresolved_clues = [
    {
      changed_path: 'backend/src/pkg/retention.py',
      referencing_path: 'scripts/legacy_runner.py',
      line: 14,
      reference: 'pkg.retention',
      reason: 'dynamic_or_unresolved',
    },
  ]
  await fixture(page)
  await page.route('**/api/v1/**/impact', route => route.fulfill({ json: richImpact, status: 200 }))
  await page.goto(url + '?mode=dependencies&commit=' + sha)
  await page.getByRole('button', { name: 'Xem thay đổi và ảnh hưởng', exact: true }).click()
  await expect(page.locator('.repo-pair')).toContainText('Gốc mã nguồn: backend/src')
  await page.locator('.repo-change-list').getByRole('button', { name: /retention\.py/ }).click()
  await expect(page.locator('.repo-symbol-chips')).toContainText('prune_expired')
  await expect(page.locator('.repo-diff-lines')).toContainText('def prune_expired(days=30):')
  await expect(page.locator('.repo-impact-columns')).toContainText('backend/tests/test_retention.py')
  await expect(page.locator('.repo-clue-box')).toContainText('scripts/legacy_runner.py:14')
  await page.getByRole('button', { name: '0 liên kết', exact: true }).click()
  await expect(page.locator('.repo-change-list')).toContainText('docs/notes.md')
  await expect(page.locator('.repo-change-list')).not.toContainText('retention.py')
  await page.locator('.repo-change-list').getByRole('button', { name: /docs\/notes\.md/ }).click()
  await expect(page.locator('.repo-impact-columns')).toContainText('ngoài phạm vi phân tích đồ thị AST')
})

test('first architecture shows persisted progress and never automatically invokes AI', async ({ page }) => {
  const state = await fixture(page, { initial: true })
  await page.goto(url)
  await expect(page.locator('.repo-progress')).toContainText('3/3 file')
  await expect(page.getByRole('heading', { name: 'Kiến trúc dự án', exact: true })).toBeVisible()
  await page.reload()
  await expect(page.locator('.repo-semantic')).toBeVisible()
  expect(state.aiRequested).toBe(false)
})

for (const theme of ['light', 'dark']) test(`responsive, keyboard and exports in ${theme}`, async ({ page }) => {
  await fixture(page)
  await page.addInitScript(theme => localStorage.setItem('smartregression.theme', theme), theme)
  await page.goto(url)
  await expect(page.locator('.repo-semantic')).toBeVisible()
  for (const width of [1440, 768, 390]) {
    await page.setViewportSize({ width, height: 1000 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBeTruthy()
    await page.screenshot({ path: `../var/ux-upgrade/browser/architecture-${theme}-${width}.png`, fullPage: true })
  }
  await page.getByText('Xuất sơ đồ', { exact: true }).click()
  const download = page.waitForEvent('download')
  await page.getByRole('button', { name: 'JSON', exact: true }).click()
  const output = JSON.parse(await fs.readFile(await (await download).path(), 'utf8'))
  expect(output.artifact.schema_version).toBe('2.0.0'); expect(output.artifact.commit).toBe(sha)
  await page.emulateMedia({ reducedMotion: 'reduce', media: 'print' })
  await expect(page.locator('.sr-diagram-print')).toBeVisible()
})
