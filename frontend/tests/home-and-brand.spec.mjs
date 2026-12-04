import { test, expect } from '@playwright/test'

async function guestFixture(page) {
  await page.route('**/api/v1/**', route => {
    const path = new URL(route.request().url()).pathname
    if (path.endsWith('/capabilities')) return route.fulfill({ json: { local_demo: false } })
    return route.fulfill({ status: 401, json: { code: 'authentication_required' } })
  })
}

async function authedFixture(page) {
  const projects = [
    {
      schema_version: '1.0.0',
      id: '11111111-1111-4111-8111-111111111111',
      title: 'SmartRegression AI',
      description: 'Phân tích ảnh hưởng tĩnh AST & chọn test hồi quy',
      repository_url: 'https://github.com/kokoreina/smartregression-ai',
      archived: false,
      deleted: false,
      version: 1,
      access_role: 'owner',
      created_at: '2026-12-01T00:00:00Z',
      updated_at: '2026-12-04T00:00:00Z',
    },
    {
      schema_version: '1.0.0',
      id: '22222222-2222-4222-8222-222222222222',
      title: 'archify',
      description: 'Kiến trúc tổng thể',
      repository_url: 'https://github.com/tt-a1i/archify',
      archived: true,
      deleted: false,
      version: 1,
      access_role: 'owner',
      created_at: '2026-12-01T00:00:00Z',
      updated_at: '2026-12-04T00:00:00Z',
    },
  ]
  await page.route('**/api/v1/**', route => {
    const url = new URL(route.request().url())
    const path = url.pathname
    if (path.endsWith('/capabilities')) return route.fulfill({ json: { local_demo: false } })
    if (path.endsWith('/auth/csrf')) return route.fulfill({ json: { token: 'fixture-csrf' } })
    if (path.endsWith('/auth/me')) {
      return route.fulfill({
        json: {
          schema_version: '1.0.0',
          id: 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',
          email: 'owner@example.com',
          display_name: 'admin',
          verified: true,
        },
      })
    }
    if (path === '/api/v1/notifications/unread-count') {
      return route.fulfill({
        json: {
          schema_version: '1.0.0',
          unread_notifications: 1,
          pending_invites: 0,
          total_badge: 1,
          focus_unread: 1,
        },
      })
    }
    if (path === '/api/v1/notifications') {
      return route.fulfill({
        json: {
          schema_version: '1.0.0',
          items: [
            {
              id: 'notif-1',
              project_id: '11111111-1111-4111-8111-111111111111',
              project_title: 'SmartRegression AI',
              branch: 'main',
              base_commit: 'aaaa1111',
              target_commit: 'dda8c080',
              commit_count: 1,
              commits: [{ sha: 'dda8c080', message: 'Cập nhật luồng phân tích kiến trúc', author: 'KaiTrann' }],
              authors: [{ display_name: 'KaiTrann', github_login: 'KaiTrann', attribution: 'profile_link' }],
              summary: { changed_file_count: 3 },
              touches_my_scope: true,
              matched_strength: 'high',
              matched_watch_paths: ['backend/src/smartregression/application'],
              matched_impact_files: ['backend/src/smartregression/application/architecture_system.py'],
              read_at: null,
              my_ack: null,
              created_at: '2026-12-05T02:00:00Z',
            },
          ],
          next_cursor: null,
        },
      })
    }
    if (path === '/api/v1/projects') {
      const archived = url.searchParams.get('archived') === 'true'
      const deleted = url.searchParams.get('deleted') === 'true'
      const items = deleted ? [] : projects.filter(p => p.archived === archived)
      return route.fulfill({ json: { items, next_cursor: null } })
    }
    return route.fulfill({ status: 404, json: { code: 'not_found' } })
  })
}

test('home page renders Emerald Delta Prism logo, functional toolbar, 5-panel accordion, and fits all widths in both themes', async ({ page }) => {
  await guestFixture(page)
  await page.goto('/')

  await expect(page.getByRole('heading', { level: 1, name: /Hiểu rõ tác động từng commit/ })).toBeVisible()
  await expect(page.locator('.sr-home-brand svg.brand-logo-svg')).toBeVisible()
  await expect(page.getByRole('link', { name: 'Đăng nhập', exact: true })).toHaveAttribute('href', '/login')
  await expect(page.getByRole('link', { name: /Bắt đầu ngay/ })).toHaveAttribute('href', '/register')

  await expect(page.locator('.sr-acc-panel').nth(2)).toHaveClass(/is-active/)
  await expect(page.locator('.sr-accordion-caption')).toContainText('03 · Hiểu rõ ảnh hưởng từng commit')

  await page.locator('.sr-acc-panel').nth(0).locator('.sr-acc-head-btn').click()
  await expect(page.locator('.sr-acc-panel').nth(0)).toHaveClass(/is-active/)
  await expect(page.locator('.sr-accordion-caption')).toContainText('01 · Kiến trúc tổng thể dự án')

  await page.getByRole('button', { name: /Khám phá/ }).click()
  await page.getByRole('menuitem', { name: /05 · Kiểm thử hồi quy ưu tiên/ }).click()
  await expect(page.locator('.sr-acc-panel').nth(4)).toHaveClass(/is-active/)

  const pauseBtn = page.locator('.sr-pause-btn')
  await pauseBtn.click()
  await expect(pauseBtn).toHaveAttribute('aria-pressed', 'true')
  await pauseBtn.click()
  await expect(pauseBtn).toHaveAttribute('aria-pressed', 'false')

  for (const mode of ['dark', 'light']) {
    await page.emulateMedia({ colorScheme: mode })
    await expect(page.locator('html')).toHaveAttribute('data-theme', mode)
    for (const width of [1440, 768, 390]) {
      await page.setViewportSize({ width, height: 900 })
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1),
        `home overflow (${mode}) at ${width}px`,
      ).toBe(true)
    }
  }
})

test('login and register screens expose Google, GitHub, email account creation, and mode switching honestly', async ({ page }) => {
  await guestFixture(page)
  await page.emulateMedia({ colorScheme: 'dark' })
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto('/login')

  await expect(page.locator('.auth-story svg.brand-logo-svg')).toBeVisible()
  const submitBtn = page.getByRole('button', { name: 'Đăng nhập', exact: true })
  const googleBtn = page.getByRole('button', { name: 'Google', exact: true })
  const githubBtn = page.getByRole('button', { name: 'GitHub', exact: true })
  await expect(googleBtn).toBeVisible()
  await expect(githubBtn).toBeVisible()
  const submitBox = await submitBtn.boundingBox()
  const googleBox = await googleBtn.boundingBox()
  expect(googleBox.y).toBeGreaterThan(submitBox.y)

  await googleBtn.click()
  await expect(page.locator('.auth-oauth-notice')).toContainText('Google OAuth')
  await githubBtn.click()
  await expect(page.locator('.auth-oauth-notice')).toContainText('GitHub')

  await page.getByRole('link', { name: 'Tạo tài khoản', exact: true }).click()
  await expect(page).toHaveURL(/\/register$/)
  await expect(page.getByRole('heading', { name: 'Tạo tài khoản' })).toBeVisible()
  const regSubmitBox = await page.getByRole('button', { name: 'Tạo tài khoản', exact: true }).boundingBox()
  const regGoogleBox = await page.getByRole('button', { name: 'Google', exact: true }).boundingBox()
  expect(regGoogleBox.y).toBeGreaterThan(regSubmitBox.y)
  await expect(page.getByRole('button', { name: 'GitHub', exact: true })).toBeVisible()
})

test('authenticated workspace shows Delta Prism logo, redesigned Bento dashboard with live alerts, shortcuts, and clean project cards', async ({ page }) => {
  await authedFixture(page)
  await page.goto('/')
  await expect(page.getByRole('link', { name: /Vào không gian làm việc/ })).toHaveAttribute('href', '/app')

  await page.emulateMedia({ colorScheme: 'dark' })
  await page.setViewportSize({ width: 1440, height: 900 })
  await page.goto('/app')
  await expect(page.locator('.workspace-sidebar svg.brand-logo-svg')).toBeVisible()
  await expect(page.locator('.dash-stat-card')).toHaveCount(4)
  await expect(page.locator('.dash-stat-card').nth(0)).toContainText('1')
  await expect(page.locator('.dash-stat-card').nth(1)).toContainText('1 cần xem')
  await expect(page.locator('.dashboard-kpis')).toHaveCount(0)
  await expect(page.getByRole('link', { name: 'Kiến trúc', exact: true })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Ảnh hưởng', exact: true })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Nhật ký', exact: true })).toBeVisible()
  await expect(page.locator('.dash-alert-row')).toContainText('Cập nhật luồng phân tích kiến trúc')
  await expect(page.getByRole('link', { name: 'Kiểm tra →', exact: true })).toHaveAttribute('href', /scope_mode=mine/)

  await page.goto('/app/projects')
  await expect(page.locator('.project-card')).toHaveCount(1)
  await expect(page.locator('.project-open-link')).toHaveText('Mở dự án →')
  await expect(page.locator('.project-owner-actions')).toBeVisible()
  for (const width of [1440, 768, 390]) {
    await page.setViewportSize({ width, height: 900 })
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1),
      `projects overflow at ${width}px`,
    ).toBe(true)
  }
})
