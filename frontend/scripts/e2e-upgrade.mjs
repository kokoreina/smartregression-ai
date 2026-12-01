// Real browser/API/PostgreSQL/SMTP. GitHub and architecture provider are explicit fixtures.
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { chromium } from '@playwright/test'

const origin = 'http://127.0.0.1:8150'
const root = new URL('../../var/ux-upgrade/integrated/', import.meta.url)
await fs.mkdir(root, { recursive: true })
const browser = await chromium.launch({ executablePath: process.env.SMARTREGRESSION_TEST_CHROMIUM, headless: true })
const results = [], errors = [], sha = 'b'.repeat(40)
let previous
try {
  for (let round = 1; round <= 2; round++) {
    const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, acceptDownloads: true })
    const page = await context.newPage()
    page.on('pageerror', error => errors.push(error.message))
    const email = `upgrade_${Date.now()}_${round}@example.com`, password = 'Synthetic browser password 2026!'
    await page.goto(origin + '/register')
    await page.getByLabel('Tên hiển thị', { exact: true }).fill('Synthetic upgrade acceptance')
    await page.getByLabel('Email', { exact: true }).fill(email)
    await page.getByLabel('Mật khẩu', { exact: true }).fill(password)
    await page.getByLabel('Nhập lại mật khẩu', { exact: true }).fill(password)
    await page.getByRole('button', { name: 'Tạo tài khoản', exact: true }).click()
    await page.waitForURL('**/check-email')
    const inbox = await context.request.get(`${origin}/__test__/mail?email=${email}`, { headers: { 'X-Test-Inbox': 'synthetic-e2e-only' } })
    const link = (await inbox.json()).messages.findLast(item => item.body.includes('/verify-email#token=')).body.trim()
    assert(link.startsWith(origin + '/verify-email#token='))
    await page.goto(link)
    await page.getByRole('button', { name: 'Xác nhận email', exact: true }).click()
    await page.getByText('Email đã được xác thực.', { exact: false }).waitFor()
    await page.goto(origin + '/login')
    await page.getByLabel('Email', { exact: true }).fill(email)
    await page.getByLabel('Mật khẩu', { exact: true }).fill(password)
    await page.getByRole('button', { name: 'Đăng nhập', exact: true }).click()
    await page.waitForURL('**/app')
    await page.goto(origin + '/app/projects?create=1')
    await page.getByLabel('Tên dự án', { exact: true }).fill(`Upgrade rehearsal ${round}`)
    await page.getByLabel('URL repo GitHub public', { exact: true }).fill('https://github.com/owner/repo')
    await page.getByRole('button', { name: 'Tạo dự án', exact: true }).click()
    await page.waitForURL(/\/app\/projects\/[0-9a-f-]{36}$/)
    const project = new URL(page.url()).pathname.split('/').at(-1)
    const url = `${origin}/app/projects/${project}`
    await page.goto(url)
    await page.locator('.repo-semantic').waitFor({ timeout: 60000 })
    assert.equal(await page.getByLabel('10 phiên bản gần nhất').count(), 0)
    await page.locator('.repo-role-details').getByRole('button', { name: 'Hướng dẫn sử dụng', exact: true }).click()
    await page.getByRole('button', { name: 'Mở bằng chứng', exact: true }).click()
    await page.locator('.repo-evidence pre').waitFor()
    assert((await page.locator('.repo-evidence pre').textContent()).includes('library'))
    const grant = await context.request.post(`${origin}/__test__/grant?email=${email}`, { headers: { 'X-Test-Inbox': 'synthetic-e2e-only' } })
    assert.equal(grant.status(), 200)
    await page.getByRole('button', { name: 'Xem dữ liệu trước khi gửi' }).click()
    await page.getByLabel('Tôi đồng ý gửi thông tin dự án và bằng chứng đã hiển thị.').check()
    await page.getByLabel('Tôi đồng ý gửi các trích đoạn nội dung ở trên cho Gemini.').check()
    await page.getByRole('button', { name: 'Tạo sơ đồ kiến trúc bằng AI' }).click()
    await page.getByRole('heading', { name: 'Giải thích bằng AI đã lưu' }).waitFor({ timeout: 30000 })
    const saved = await (await context.request.get(`${origin}/api/v1/projects/${project}/architecture`)).json()
    assert.equal(saved.artifact.model, 'synthetic-architecture-fixture')
    await page.reload()
    await page.getByRole('heading', { name: 'Giải thích bằng AI đã lưu' }).waitFor()
    await page.getByText('Xuất sơ đồ', { exact: true }).click()
    for (const format of ['JSON', 'SVG', 'PNG']) {
      const wait = page.waitForEvent('download')
      await page.getByRole('button', { name: format, exact: true }).click()
      const download = await wait, dest = new URL(`architecture-${round}.${format.toLowerCase()}`, root)
      await download.saveAs(fileURLToPath(dest))
      const bytes = await fs.readFile(dest)
      if (format === 'JSON') assert.equal(JSON.parse(bytes).artifact.schema_version, '2.0.0')
      if (format === 'SVG') assert(bytes.toString().includes(sha))
      if (format === 'PNG') assert.equal(bytes[0], 137)
    }
    await page.emulateMedia({ media: 'print' })
    await page.pdf({ path: fileURLToPath(new URL(`architecture-${round}.pdf`, root)), format: 'A4', landscape: true, printBackground: true })
    await page.emulateMedia({ media: 'screen' })
    await page.goto(url + '?mode=dependencies&commit=' + sha)
    await page.getByRole('button', { name: 'Xem thay đổi và ảnh hưởng', exact: true }).click()
    await page.locator('.repo-change-list').waitFor({ timeout: 60000 })
    assert((await page.locator('.repo-change-list').textContent()).includes('src/math.py'))
    await page.locator('.repo-change-list').getByRole('button', { name: /src\/math.py/ }).click()
    assert((await page.locator('.repo-change-grid').textContent()).includes('app.py'))
    const job = new URL(page.url()).searchParams.get('job')
    const response = await context.request.get(`${origin}/api/v1/projects/${project}/analysis-jobs/${job}/impact`)
    assert.equal(response.status(), 200)
    const impact = await response.json()
    assert.equal(impact.base, 'a'.repeat(40)); assert(impact.impact.direct.includes('app.py'))
    await page.reload()
    await page.locator('.repo-change-list').waitFor()
    await page.screenshot({ path: fileURLToPath(new URL(`changes-${round}.png`, root)), fullPage: true })
    if (previous) {
      for (const suffix of ['architecture', `analysis-jobs/${previous.job}`, `architecture/source?commit=${sha}&path=README.md`]) {
        assert.equal((await context.request.get(`${origin}/api/v1/projects/${previous.project}/${suffix}`)).status(), 404)
      }
    }
    previous = { project, job }
    results.push({ round, passed: true, scope: 'real PostgreSQL/SMTP/session; synthetic GitHub and fake provider', checks: ['signup-verify-login', 'automatic-index', 'source-evidence', 'explicit-consent', 'saved-replay', 'svg-png-json-pdf', 'actual-parent-impact', 'reload', ...(round === 2 ? ['cross-owner404'] : [])] })
    await context.close()
  }
  assert.deepEqual(errors, [])
} finally {
  await fs.writeFile(new URL('results.json', root), JSON.stringify({ results, pageErrors: errors, passed: results.length === 2 && !errors.length }, null, 2))
  await browser.close()
}
console.log(JSON.stringify({ passed: true, rounds: results.length, artifact: fileURLToPath(root) }))
