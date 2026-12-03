import { test, expect } from '@playwright/test'
import fs from 'node:fs/promises'

const fixtures = JSON.parse(await fs.readFile(new URL('./fixtures/diagrams.json', import.meta.url), 'utf8'))
const id = '11111111-1111-4111-8111-111111111111'
const sha = 'a'.repeat(40)
// Historical module artifacts keep an explicit legacy route; new UX has separate coverage.
const url = `/app/projects/${id}/explorer?legacy=module&commit=${sha}`

async function fixture(page, { delayed = false } = {}) {
  const calls = [], states = {}
  await page.route('**/api/v1/**', async route => {
    const req = route.request(), p = new URL(req.url()).pathname.replace('/api/v1', '')
    const send = (json, status = 200) => route.fulfill({ json, status })
    if (p === '/auth/me') return send({ id, display_name: 'Synthetic diagram tester', email: 'fixture@example.com', verified: true })
    if (p === '/auth/csrf') return send({ token: 'synthetic-csrf' })
    if (p === '/capabilities') return send({ local_demo: false })
    if (p === '/chatbot/guide') return send({ introduction: 'Synthetic fixture', topics: [], limitations: [] })
    if (p === '/projects') return send({ items: [{ id, title: 'Synthetic diagram fixture', repository_url: 'https://github.com/example/diagram-demo' }], next_cursor: null })
    if (p.endsWith('/repository')) return send({ repository_url: 'https://github.com/example/diagram-demo', full_name: 'example/diagram-demo', default_branch: 'main', commits: [{ sha, message: 'Synthetic fixture' }] })
    if (p.includes('/state/')) {
      const mode = p.split('/').at(-1)
      if (req.method() === 'GET') return send(states[mode] ?? null)
      const value = req.postDataJSON(); states[mode] = { ...value, version: value.version + 1 }; return send(states[mode])
    }
    if (p.endsWith(`/diagrams/${sha}`)) {
      const query = req.postDataJSON(); calls.push(query)
      if (delayed && query.mode === 'architecture') await new Promise(resolve => setTimeout(resolve, 800))
      const key = query.mode + (query.mode === 'structure' && query.expanded?.includes('app') ? '-expanded' : '')
      const doc = structuredClone(fixtures.documents[key])
      if (doc.view_query && query.orientation) doc.view_query.orientation = query.orientation
      if (query.search) { doc.nodes = doc.nodes.filter(n => n.path === '' || n.path.includes(query.search) || n.path === 'app'); const ids = new Set(doc.nodes.map(n => n.id)); doc.edges = doc.edges.filter(e => ids.has(e.source) && ids.has(e.target)) }
      return send(doc)
    }
    if (p.endsWith('/reading-guide')) return send({ schema_version: '1.0.0', commit: sha, steps: [], limitations: [], entrypoint_status: 'unknown' })
    if (p.endsWith('/impact')) return send({ code: 'snapshot_not_ready' }, 409)
    if (p.endsWith('/source')) return send({ commit: sha, path: 'app/main.js', line_start: 1, line_end: 1, content: 'export function main() {}' })
    if (p.endsWith('/notes')) return send({ items: [] })
    return send({ code: 'synthetic_endpoint_not_found' }, 404)
  })
  return calls
}

test('structure works without snapshot, opens branches and does not submit analysis on Enter', async ({ page }) => {
  const calls = await fixture(page)
  await page.goto(url)
  await expect(page.getByRole('heading', { name: 'Cấu trúc repository', exact: true })).toBeVisible()
  await expect(page.getByText('Archify layout', { exact: true })).toHaveCount(0)
  await page.getByRole('button', { name: 'Mở app', exact: true }).click()
  await expect(page.locator('.sr-diagram-card strong', { hasText: 'main.js' })).toBeVisible()
  await page.getByLabel('Tìm trong sơ đồ', { exact: true }).fill('main.js')
  await page.getByLabel('Tìm trong sơ đồ', { exact: true }).press('Enter')
  await expect.poll(() => calls.at(-1)?.search).toBe('main.js')
  expect(calls.every(c => c.mode === 'structure')).toBeTruthy()
  await expect(page.getByLabel('Phiên bản mã nguồn', { exact: true })).toHaveValue(sha)
})

test('architecture walkthrough, evidence and downloads use the pinned snapshot', async ({ page }) => {
  await fixture(page)
  await page.goto(url + '&mode=architecture')
  await expect(page.getByRole('heading', { name: 'Kiến trúc module', exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Khám phá từng bước →' }).click()
  await expect(page.locator('.sr-walkthrough-step')).toContainText('1/')
  await page.getByRole('button', { name: 'Tiếp', exact: true }).click()
  await expect(page.locator('.sr-walkthrough-step')).toContainText('2/')
  await page.getByRole('button', { name: 'Xem bằng chứng', exact: true }).click()
  await expect(page.locator('.sr-diagram-inspector')).toContainText('Bằng chứng trong mã nguồn')
  await page.getByRole('button', { name: 'Thoát flow', exact: true }).click()
  await page.getByText('Xuất sơ đồ', { exact: true }).click()
  const download = page.waitForEvent('download')
  await page.getByRole('button', { name: 'SVG', exact: true }).click()
  const svg = await download
  expect(svg.suggestedFilename()).toContain(sha.slice(0, 10))
  expect(await fs.readFile(await svg.path(), 'utf8')).toContain(sha)
  const pngDownload = page.waitForEvent('download')
  await page.getByRole('button', { name: 'PNG', exact: true }).click()
  const png = await fs.readFile(await (await pngDownload).path())
  expect([...png.subarray(0, 8)]).toEqual([137, 80, 78, 71, 13, 10, 26, 10])
  await page.screenshot({ path: '../var/diagrams-browser/architecture-desktop.png', fullPage: true })
})

test('commit input follows navigation and old diagram is hidden on a new SHA', async ({ page }) => {
  await fixture(page)
  await page.goto(url)
  await expect(page.getByText('Archify layout', { exact: true })).toHaveCount(0)
  const next = 'b'.repeat(40)
  await page.getByLabel('Phiên bản mã nguồn', { exact: true }).fill(next)
  await page.getByRole('button', { name: 'Mở phiên bản', exact: true }).click()
  await expect(page).toHaveURL(new RegExp(`commit=${next}`))
  await expect(page.getByText('Archify layout', { exact: true })).toHaveCount(0)
  await expect(page.getByLabel('Phiên bản mã nguồn', { exact: true })).toHaveValue(next)
  await page.goBack()
  await expect(page.getByLabel('Phiên bản mã nguồn', { exact: true })).toHaveValue(sha)
  await expect(page.getByText('Archify layout', { exact: true })).toHaveCount(0)
})

test('late architecture response cannot overwrite the dependencies mode', async ({ page }) => {
  await fixture(page, { delayed: true })
  await page.goto(url)
  await expect(page.getByText('Archify layout', { exact: true })).toHaveCount(0)
  await page.getByRole('button', { name: 'Kiến trúc Tổng quan module và luồng quan hệ' }).click()
  await page.getByRole('button', { name: 'Phụ thuộc Imports, lời gọi và ảnh hưởng tiềm năng' }).click()
  await expect(page.getByRole('heading', { name: 'Quan hệ phụ thuộc', exact: true })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Kiến trúc module', exact: true })).toHaveCount(0)
})

test('mobile and reduced motion keep list, details and keyboard controls usable', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await fixture(page)
  await page.goto(url + '&mode=architecture')
  await expect(page.getByText('Archify layout', { exact: true })).toHaveCount(0)
  await page.getByRole('button', { name: 'Danh sách', exact: true }).click()
  await page.locator('.sr-diagram-navigator').getByRole('button', { name: /billing/ }).first().click()
  await expect(page.locator('.sr-diagram-inspector')).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBeTruthy()
  await page.getByRole('button', { name: 'Sơ đồ', exact: true }).click()
  await page.getByRole('button', { name: 'Khám phá từng bước →' }).click()
  await expect(page.getByRole('button', { name: 'Phát', exact: true })).toBeDisabled()
  await page.screenshot({ path: '../var/diagrams-browser/architecture-mobile.png', fullPage: true })
})

test('tablet, dark theme and print preserve layout and snapshot provenance', async ({ page }) => {
  await fixture(page)
  await page.addInitScript(() => localStorage.setItem('smartregression.theme', 'dark'))
  await page.setViewportSize({ width: 768, height: 1024 })
  await page.goto(url + '&mode=architecture')
  await expect(page.getByText('Archify layout', { exact: true })).toHaveCount(0)
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBeTruthy()
  await page.screenshot({ path: '../var/diagrams-browser/architecture-tablet-dark.png', fullPage: true })
  await page.emulateMedia({ media: 'print' })
  await expect(page.locator('.sr-diagram-print')).toBeVisible()
  await expect(page.locator('.sr-diagram-print')).toContainText(sha)
  await expect(page.locator('.sr-diagram-print img')).toHaveAttribute('src', /^data:image\/svg\+xml/)
})

test('switching structure tree orientation to right updates query and right-edge branch cards', async ({ page }) => {
  const calls = await fixture(page)
  await page.goto(url)
  await expect(page.getByRole('heading', { name: 'Cấu trúc repository', exact: true })).toBeVisible()
  await expect(page.locator('.sr-diagram-card.is-right-tree')).toHaveCount(0)
  await page.getByLabel('Hướng cây').selectOption('right')
  await expect.poll(() => calls.at(-1)?.orientation).toBe('right')
  await expect(page.locator('.sr-diagram-card.is-right-tree').first()).toBeVisible()
})
