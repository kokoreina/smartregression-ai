import { test, expect } from '@playwright/test'

const id = '11111111-1111-4111-8111-111111111111'
const path = `/app/projects/${id}?section=settings`

async function fixture(page, { locked = false, conflict = false, failSave = false } = {}) {
  let project = { id, schema_version: '1.0.0', title: 'Dự án quản lý · DEMO', description: 'Fixture kiểm thử', repository_url: 'https://github.com/example/demo', archived: false, deleted: false, repository_locked: locked, version: 1, created_at: '2026-11-23T00:00:00Z', updated_at: '2026-11-23T00:00:00Z' }
  const calls = []
  await page.route('**/api/v1/**', async route => {
    const req = route.request(); const url = new URL(req.url()); const p = url.pathname.replace('/api/v1', '')
    const send = (json, status = 200) => route.fulfill({ json, status })
    if (p === '/auth/me') return send({ id, display_name: 'DEMO tester', email: 'fixture@example.com', verified: true })
    if (p === '/auth/csrf') return send({ token: 'fixture-csrf' })
    if (p === '/chatbot/guide') return send({ introduction: 'DEMO', topics: [], limitations: [], model: 'gemini-3.8-flash' })
    if (p === '/projects') return send({ items: project.deleted === (url.searchParams.get('deleted') === 'true') && (project.deleted || project.archived === (url.searchParams.get('archived') === 'true')) ? [project] : [], next_cursor: null })
    if (p === `/projects/${id}` && req.method() === 'GET') return project.deleted ? send({ code: 'project_not_found' }, 404) : send(project)
    if (p === `/projects/${id}/activity`) return send({ items: [] })
    if (p.startsWith(`/projects/${id}`) && req.method() !== 'GET') {
      const body = req.postDataJSON(); calls.push({ method: req.method(), path: p, body })
      if (conflict) return send({ code: 'version_conflict' }, 409)
      if (failSave && req.method() === 'PATCH') return send({ code: 'project_storage_unavailable' }, 503)
      if (req.method() === 'DELETE') { project = { ...project, deleted: true, version: project.version + 1 }; return route.fulfill({ status: 204 }) }
      if (p.endsWith('/recover')) project = { ...project, deleted: false, version: project.version + 1 }
      else if (p.endsWith('/archive')) project = { ...project, archived: true, version: project.version + 1 }
      else if (p.endsWith('/restore')) project = { ...project, archived: false, version: project.version + 1 }
      else project = { ...project, ...body, version: project.version + 1 }
      return send(project)
    }
    return send({ code: 'fixture_not_found' }, 404)
  })
  return calls
}

test('project cards expose edit, confirmed delete, trash and recover', async ({ page }) => {
  const calls = await fixture(page)
  await page.goto('/app/projects')
  await expect(page.getByRole('link', { name: 'Sửa dự án', exact: true })).toHaveAttribute('href', path)
  await page.getByRole('button', { name: 'Xóa dự án', exact: true }).click()
  const dialog = page.getByRole('dialog')
  await expect(dialog).toContainText('có thể khôi phục')
  await page.keyboard.press('Escape')
  await expect(page.getByRole('button', { name: 'Xóa dự án', exact: true })).toBeFocused()
  expect(calls).toHaveLength(0)
  await page.getByRole('button', { name: 'Xóa dự án', exact: true }).click()
  await dialog.getByRole('button', { name: 'Chuyển vào Thùng rác' }).click()
  await expect(page.locator('.form-notice[role="status"]')).toContainText('Đã chuyển')
  await expect(page.locator('.project-card')).toHaveCount(0)
  await page.getByRole('button', { name: 'Thùng rác', exact: true }).click()
  await expect(page.locator('.project-card')).toContainText('Trong Thùng rác')
  await expect(page.locator('.project-card a')).toHaveCount(0)
  await page.getByRole('button', { name: 'Khôi phục dự án', exact: true }).click()
  await expect(page.locator('.form-notice[role="status"]')).toContainText('Đã khôi phục')
  await page.getByRole('button', { name: 'Đang hoạt động', exact: true }).click()
  await expect(page.locator('.project-card')).toHaveCount(1)
  expect(calls.map(c => c.method)).toEqual(['DELETE', 'POST'])
  expect(calls.map(c => c.body.version)).toEqual([1, 2])
})

test('saving title and repository announces success and retains data after reload', async ({ page }) => {
  const calls = await fixture(page)
  await page.goto(path)
  await expect(page.getByRole('button', { name: 'Lưu thay đổi', exact: true })).toBeDisabled()
  await page.getByLabel('Tên dự án', { exact: true }).fill('Dự án đã sửa · DEMO')
  await page.getByLabel('URL repo GitHub public', { exact: true }).fill('https://github.com/andialbrecht/sqlparse')
  await page.getByRole('button', { name: 'Lưu thay đổi', exact: true }).click()
  await expect(page.getByRole('status')).toHaveText('Đã lưu thay đổi dự án thành công.')
  expect(calls[0].body.repository_url).toBe('https://github.com/andialbrecht/sqlparse')
  await page.reload()
  await expect(page.getByLabel('Tên dự án', { exact: true })).toHaveValue('Dự án đã sửa · DEMO')
  await expect(page.getByLabel('URL repo GitHub public', { exact: true })).toHaveValue('https://github.com/andialbrecht/sqlparse')
})

test('locked repo explains provenance and title remains editable', async ({ page }) => {
  await fixture(page, { locked: true })
  await page.goto(path)
  await expect(page.getByLabel('URL repo GitHub public', { exact: true })).toBeDisabled()
  await expect(page.locator('#edit-repository-hint')).toContainText('giữ đúng nguồn kết quả')
  await page.getByRole('link', { name: 'Tạo dự án mới', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Dự án mới', exact: true })).toBeVisible()
})

test('archive explains read-only history and restore announces success', async ({ page }) => {
  const calls = await fixture(page)
  await page.goto(path)
  await page.getByRole('button', { name: 'Lưu trữ dự án', exact: true }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Xác nhận lưu trữ' }).click()
  await expect(page.locator('.project-feedback')).toContainText('Đã lưu trữ dự án')
  await expect(page.getByRole('link', { name: 'Thử thay đổi · What-if' })).toHaveCount(0)
  await page.getByRole('button', { name: 'Khôi phục dự án', exact: true }).click()
  await expect(page.locator('.project-feedback')).toContainText('Đã khôi phục dự án')
  expect(calls.map(c => c.path)).toEqual([`/projects/${id}/archive`, `/projects/${id}/restore`])
})

for (const options of [{ conflict: true }, { failSave: true }]) {
  test(`failed save keeps edits and never announces success: ${JSON.stringify(options)}`, async ({ page }) => {
    await fixture(page, options)
    await page.goto(path)
    await page.getByLabel('Tên dự án', { exact: true }).fill('Chưa lưu · DEMO')
    await page.getByRole('button', { name: 'Lưu thay đổi', exact: true }).click()
    await expect(page.getByRole('alert')).toBeVisible()
    await expect(page.getByLabel('Tên dự án', { exact: true })).toHaveValue('Chưa lưu · DEMO')
    await expect(page.locator('.project-feedback')).toHaveCount(0)
  })
}

test('settings delete redirects to list with success; controls fit a narrow screen', async ({ page }) => {
  await fixture(page)
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto(path)
  await page.getByRole('button', { name: 'Xóa dự án', exact: true }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Chuyển vào Thùng rác' }).click()
  await expect(page).toHaveURL(/\/app\/projects$/)
  await expect(page.locator('.form-notice[role="status"]')).toContainText('Đã chuyển')
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
})

test('project settings and management actions reflow in both themes', async ({ page }, testInfo) => {
  await fixture(page)
  await page.goto(path)
  await expect(page.getByLabel('Tên dự án', { exact: true })).toBeVisible()
  for (const theme of ['light', 'dark']) {
    await page.evaluate(value => { document.documentElement.dataset.theme = value }, theme)
    for (const width of [1440, 768, 390]) {
      await page.setViewportSize({ width, height: 1000 })
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
      await page.screenshot({ path: testInfo.outputPath(`settings-${theme}-${width}.png`), fullPage: true })
    }
  }
})
