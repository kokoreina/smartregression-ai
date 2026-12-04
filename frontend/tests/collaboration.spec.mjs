import { test, expect } from '@playwright/test'

const projectId = '11111111-1111-4111-8111-111111111111'
const ownerId = '22222222-2222-4222-8222-222222222222'
const memberId = '33333333-3333-4333-8333-333333333333'
const notifId = '44444444-4444-4444-8444-444444444444'
const inviteId = '55555555-5555-4555-8555-555555555555'
const commitSha = 'a'.repeat(40)
const baseSha = 'b'.repeat(40)

function makeNotification(role, { readAt = null, aiSummary = null, touches = true } = {}) {
  return {
    id: notifId,
    project_id: projectId,
    project_title: 'SmartRegression',
    repository_url: 'https://github.com/kokoreina/smartregression-ai',
    your_role: role,
    branch: 'main',
    base_commit: baseSha,
    target_commit: commitSha,
    commit_count: 1,
    authors: [
      {
        display_name: 'Trần Hùng Khánh',
        user_id: memberId,
        role: 'member',
        github_login: 'KaiTrann',
        avatar_url: null,
        attribution: 'profile_link',
        committer_login: 'KaiTrann',
      },
    ],
    commits: [
      {
        sha: commitSha,
        message: 'feat(collab): add notification bell and commit feed',
        date: '2026-12-03T12:00:00Z',
        author: {
          display_name: 'Trần Hùng Khánh',
          user_id: memberId,
          role: 'member',
          github_login: 'KaiTrann',
          avatar_url: null,
          attribution: 'profile_link',
          committer_login: 'KaiTrann',
        },
      },
    ],
    summary: {
      coverage_status: 'complete',
      changed_file_count: 2,
      total_added_lines: 42,
      total_removed_lines: 7,
      areas: [{ area: 'frontend/src', file_count: 2, added: 1, modified: 1, deleted: 0 }],
      changed_paths: ['frontend/src/features/projects/NotificationBell.tsx'],
      top_symbols: [
        {
          path: 'frontend/src/features/projects/NotificationBell.tsx',
          name: 'NotificationBell',
          kind: 'function',
          change: 'added',
        },
      ],
      direct_impact_paths: ['frontend/src/app/Application.tsx'],
      indirect_impact_paths: [],
      direct_impact_count: 1,
      indirect_impact_count: 0,
      unresolved_clue_count: 0,
      source_roots: ['frontend/src'],
      limitations: [],
    },
    ai_summary: aiSummary,
    read_at: readAt,
    touches_my_scope: touches,
    matched_watch_paths: touches ? ['frontend/src'] : [],
    matched_reason: touches ? 'direct_change' : null,
    created_at: '2026-12-03T12:05:00Z',
  }
}

async function setupFixture(page, { role = 'owner', pendingInvites = [], initialAiSummary = null } = {}) {
  let user = {
    id: role === 'owner' ? ownerId : memberId,
    display_name: role === 'owner' ? 'Chủ Dự Án' : 'Trần Hùng Khánh',
    email: role === 'owner' ? 'owner@example.com' : 'member@example.com',
    verified: true,
    github_login: role === 'owner' ? 'OwnerGH' : 'KaiTrann',
    github_user_id: role === 'owner' ? 1001 : 2002,
    github_avatar_url: null,
  }
  const project = {
    id: projectId,
    schema_version: '1.0.0',
    title: 'SmartRegression',
    description: 'Dự án cộng tác kiểm thử',
    repository_url: 'https://github.com/kokoreina/smartregression-ai',
    archived: false,
    deleted: false,
    repository_locked: false,
    version: 1,
    access_role: role,
    owner_display_name: 'Chủ Dự Án',
    created_at: '2026-12-01T00:00:00Z',
    updated_at: '2026-12-03T00:00:00Z',
  }
  let notification = makeNotification(role, { aiSummary: initialAiSummary })
  let invites = [...pendingInvites]
  let projectInvites = []
  let watchPaths = ['frontend/src']
  const members = [
    {
      user_id: ownerId,
      display_name: 'Chủ Dự Án',
      email: 'owner@example.com',
      role: 'owner',
      github_login: 'OwnerGH',
      github_user_id: 1001,
      github_avatar_url: null,
      github_source: 'profile_link',
      watch_paths: role === 'owner' ? watchPaths : [],
      joined_at: '2026-12-01T00:00:00Z',
    },
    {
      user_id: memberId,
      display_name: 'Trần Hùng Khánh',
      email: 'member@example.com',
      role: 'member',
      github_login: 'KaiTrann',
      github_user_id: 2002,
      github_avatar_url: null,
      github_source: 'profile_link',
      watch_paths: role === 'member' ? watchPaths : [],
      joined_at: '2026-12-02T00:00:00Z',
    },
  ]
  const calls = []

  await page.route('**/api/v1/**', async route => {
    const req = route.request()
    const url = new URL(req.url())
    const p = url.pathname.replace('/api/v1', '')
    const send = (json, status = 200) => route.fulfill({ json, status })

    if (p === '/capabilities') return send({ local_demo: false })
    if (p === '/auth/csrf') return send({ token: 'csrf-collab' })
    if (p === '/auth/me' && req.method() === 'GET') return send(user)
    if (p === '/auth/me' && req.method() === 'PATCH') {
      const body = req.postDataJSON()
      calls.push({ method: 'PATCH', path: p, body })
      const login = (body.github_profile || '').replace(/^https?:\/\/(www\.)?github\.com\//i, '').replace(/^@/, '').replace(/\/$/, '') || null
      user = { ...user, display_name: body.display_name, github_login: login }
      return send(user)
    }
    if (p === '/chatbot/guide') return send({ introduction: 'DEMO', topics: [], limitations: [], model: 'meta/llama-3.3-70b-instruct' })
    if (p === '/projects') return send({ items: [project], next_cursor: null })
    if (p === `/projects/${projectId}` && req.method() === 'GET') return send(project)
    if (p === `/projects/${projectId}/repository-sync`) {
      return send({
        schema_version: '1.0.0',
        cache_status: 'fresh',
        repository: {
          repository_url: project.repository_url,
          default_branch: 'main',
          commits: [{ sha: commitSha, message: 'feat(collab)', date: '2026-12-03T12:00:00Z', parents: [baseSha], author_login: 'KaiTrann', author_name: 'Khanh' }],
        },
      })
    }
    if (p === '/notifications/unread-count') {
      const unread = notification.read_at ? 0 : 1
      return send({ schema_version: '1.0.0', unread_notifications: unread, pending_invites: invites.length, total_badge: unread + invites.length })
    }
    if (p === '/invites/pending') return send(invites)
    if (p === '/invites/accept' && req.method() === 'POST') {
      const body = req.postDataJSON()
      calls.push({ method: 'POST', path: p, body })
      invites = []
      return send({ schema_version: '1.0.0', project_id: projectId, project_title: project.title, role: 'member' })
    }
    if (p === '/notifications' && req.method() === 'GET') {
      const unreadOnly = url.searchParams.get('unread_only') === 'true'
      const focusOnly = url.searchParams.get('focus_only') === 'true'
      let items = [notification]
      if (unreadOnly) items = items.filter(i => !i.read_at)
      if (focusOnly) items = items.filter(i => i.touches_my_scope)
      return send({ schema_version: '1.0.0', items, next_cursor: null })
    }
    if (p === `/notifications/${notifId}/read` && req.method() === 'POST') {
      notification = { ...notification, read_at: '2026-12-03T12:10:00Z' }
      return route.fulfill({ status: 204 })
    }
    if (p === '/notifications/read-all' && req.method() === 'POST') {
      notification = { ...notification, read_at: '2026-12-03T12:10:00Z' }
      return route.fulfill({ status: 204 })
    }
    if (p === `/projects/${projectId}/notifications/${notifId}/ai-preview` && req.method() === 'POST') {
      return send({
        schema_version: '1.0.0',
        notification_id: notifId,
        provider: 'NVIDIA NIM',
        model: 'meta/llama-3.3-70b-instruct',
        context_hash: 'c'.repeat(64),
        files: ['frontend/src/features/projects/NotificationBell.tsx'],
        bytes: 512,
        limitations: ['Chỉ gửi tóm tắt cấu trúc commit; tự động lưu cho cả nhóm sau khi tạo.'],
      })
    }
    if (p === `/projects/${projectId}/notifications/${notifId}/ai-summary` && req.method() === 'POST') {
      const body = req.postDataJSON()
      calls.push({ method: 'POST', path: p, body })
      const saved = {
        schema_version: '1.0.0',
        provider: 'NVIDIA NIM',
        model: 'meta/llama-3.3-70b-instruct',
        created_at: '2026-12-03T12:12:00Z',
        ai_request_id: null,
        headline: 'Bổ sung chuông thông báo và nhật ký thay đổi nhóm',
        what_changed: ['Hiển thị thông báo commit và tác giả GitHub trong ứng dụng'],
        attention_areas: ['Header ứng dụng và tab Nhật ký thay đổi'],
        suggested_checks: ['Kiểm tra bật tắt chuông và đánh dấu đã đọc'],
        limitations: ['Dựa trên phân tích tĩnh.'],
        evidence_paths: ['frontend/src/features/projects/NotificationBell.tsx'],
      }
      notification = { ...notification, ai_summary: saved }
      return send(saved)
    }
    if (p === `/projects/${projectId}/members` && req.method() === 'GET') {
      return send({ schema_version: '1.0.0', project_id: projectId, your_role: role, items: members })
    }
    if (p === `/projects/${projectId}/members/watch-options` && req.method() === 'GET') {
      return send({
        schema_version: '1.0.0',
        commit: commitSha,
        options: [
          { path: 'backend', label: 'backend', group: 'backend', file_count: 10, depth: 1 },
          { path: 'backend/src/payment', label: 'payment', group: 'backend', file_count: 4, depth: 3 },
          { path: 'backend/src/order', label: 'order', group: 'backend', file_count: 6, depth: 3 },
          { path: 'frontend/src', label: 'src', group: 'frontend', file_count: 15, depth: 2 },
        ],
      })
    }
    if (p === `/projects/${projectId}/members/me/watch-paths` && req.method() === 'PUT') {
      const body = req.postDataJSON()
      calls.push({ method: 'PUT', path: p, body })
      watchPaths = body.paths
      const target = members.find(m => m.user_id === (role === 'owner' ? ownerId : memberId))
      if (target) target.watch_paths = watchPaths
      return send({ paths: watchPaths })
    }
    if (p === `/projects/${projectId}/invites` && req.method() === 'GET') return send(projectInvites)
    if (p === `/projects/${projectId}/invites` && req.method() === 'POST') {
      const body = req.postDataJSON()
      calls.push({ method: 'POST', path: p, body })
      const created = {
        id: inviteId,
        project_id: projectId,
        invited_email: body.invited_email ?? null,
        status: 'pending',
        expires_at: '2026-12-10T12:00:00Z',
        created_at: '2026-12-03T12:00:00Z',
        accepted_at: null,
      }
      projectInvites = [created]
      return send({
        schema_version: '1.0.0',
        invite: created,
        invite_token: 'tok-abc-123',
        invite_path: '/app/invites/accept?token=tok-abc-123',
      }, 201)
    }
    return send({ code: 'not_found' }, 404)
  })

  return calls
}

test('account page links GitHub profile honestly and saves via PATCH /auth/me', async ({ page }) => {
  const calls = await setupFixture(page, { role: 'owner' })
  await page.goto('/app/account')
  const ghInput = page.getByLabel('Tài khoản GitHub (không bắt buộc)')
  await expect(ghInput).toHaveValue('OwnerGH')
  await ghInput.fill('https://github.com/KaiTrann')
  await page.getByRole('button', { name: 'Lưu thông tin' }).click()
  await expect(page.getByRole('status')).toContainText('@KaiTrann')
  expect(calls.some(c => c.path === '/auth/me' && c.body.github_profile === 'https://github.com/KaiTrann')).toBe(true)
})

test('owner invites member, views commit feed, and generates auto-saved shared AI summary', async ({ page }) => {
  const calls = await setupFixture(page, { role: 'owner' })
  await page.goto(`/app/projects/${projectId}?section=members`)
  await expect(page.getByRole('heading', { name: /Thành viên dự án/ })).toBeVisible()

  // Select watched module from grouped dropdown instead of manually typing paths
  await page.getByRole('button', { name: /Chọn thư mục \/ module từ dự án/ }).click()
  await page.getByLabel('Tìm thư mục hoặc module trong dự án').fill('payment')
  await page.getByLabel(/backend\/src\/payment/).check()
  await page.getByRole('button', { name: 'Lưu vùng phụ trách' }).click()
  await expect(page.getByText(/Đã lưu vùng thư mục bạn phụ trách/)).toBeVisible()
  expect(
    calls.some(
      c =>
        c.path.endsWith('/members/me/watch-paths') &&
        c.body.paths.includes('frontend/src') &&
        c.body.paths.includes('backend/src/payment'),
    ),
  ).toBe(true)

  await page.getByLabel('Email thành viên (không bắt buộc)').fill('newdev@example.com')
  await page.getByRole('button', { name: 'Tạo lời mời' }).click()
  await expect(page.getByLabel('Liên kết mời dự án')).toHaveValue(/\/app\/invites\/accept\?token=tok-abc-123/)

  // Open Commit Feed & trigger opt-in auto-saved AI summary
  await page.getByRole('button', { name: 'Nhật ký thay đổi', exact: true }).click()
  await expect(page.locator('.commit-card')).toContainText('Trần Hùng Khánh')
  await expect(page.locator('.commit-card')).toContainText('Chạm vùng bạn phụ trách')
  await page.getByRole('button', { name: /Tóm tắt đợt commit bằng AI/ }).click()
  const dialog = page.getByRole('dialog', { name: 'Xác nhận gửi tóm tắt cấu trúc cho AI' })
  await expect(dialog).toBeVisible()
  const submitBtn = dialog.getByRole('button', { name: 'Tạo & tự động lưu bản tóm tắt' })
  await expect(submitBtn).toBeDisabled()
  await dialog.getByRole('checkbox').check()
  await expect(submitBtn).toBeEnabled()
  await submitBtn.click()
  await expect(page.locator('.commit-ai-box')).toContainText('Bổ sung chuông thông báo và nhật ký thay đổi nhóm')
  expect(calls.some(c => c.path.endsWith('/ai-summary') && c.body.allow_metadata_egress === true)).toBe(true)
})

test('member sees RBAC boundaries, notification bell popover, pending invite accept, and reads shared AI summary', async ({ page }) => {
  const savedAi = {
    schema_version: '1.0.0',
    provider: 'NVIDIA NIM',
    model: 'meta/llama-3.3-70b-instruct',
    created_at: '2026-12-03T12:12:00Z',
    ai_request_id: null,
    headline: 'Tóm tắt đã lưu sẵn từ Chủ dự án',
    what_changed: ['Cập nhật thông báo nhóm'],
    attention_areas: [],
    suggested_checks: [],
    limitations: ['Phân tích tĩnh.'],
    evidence_paths: [],
  }
  await setupFixture(page, {
    role: 'member',
    initialAiSummary: savedAi,
    pendingInvites: [
      {
        id: inviteId,
        project_id: projectId,
        project_title: 'Dự án mới được mời',
        repository_url: 'https://github.com/kokoreina/smartregression-ai',
        owner_display_name: 'Chủ Dự Án',
        expires_at: '2026-12-10T12:00:00Z',
        created_at: '2026-12-03T11:00:00Z',
      },
    ],
  })

  await page.goto('/app/projects')
  // Member sees role pill and does NOT see Owner edit/delete controls
  await expect(page.locator('.project-card')).toContainText('Thành viên · bởi Chủ Dự Án')
  await expect(page.getByRole('link', { name: 'Sửa dự án' })).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Xóa dự án' })).toHaveCount(0)

  // Notification Bell shows badge = 2 (1 invite + 1 unread commit)
  const bell = page.getByRole('button', { name: /Thông báo \(2 chưa đọc\)/ })
  await expect(bell).toBeVisible()
  await bell.click()
  const popover = page.getByRole('dialog', { name: 'Trung tâm thông báo dự án' })
  await expect(popover).toContainText('Dự án mới được mời')
  await expect(popover).toContainText('Chạm vùng bạn phụ trách')
  await popover.getByRole('button', { name: 'Chấp nhận lời mời' }).click()

  // Lands on Commit Feed tab, reads Owner's auto-saved AI summary, no Owner tabs shown
  await expect(page).toHaveURL(/section=updates/)
  await expect(page.locator('.commit-ai-box')).toContainText('Tóm tắt đã lưu sẵn từ Chủ dự án')
  await expect(page.getByRole('button', { name: 'Cài đặt', exact: true })).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Lịch sử', exact: true })).toHaveCount(0)
})

test('invite accept page works via shareable link token', async ({ page }) => {
  const calls = await setupFixture(page, { role: 'member' })
  await page.goto('/app/invites/accept?token=share-link-xyz')
  await expect(page.getByRole('heading', { name: 'Tham gia dự án' })).toBeVisible()
  await page.getByRole('button', { name: 'Xác nhận tham gia dự án' }).click()
  await expect(page).toHaveURL(/section=updates/)
  expect(calls.some(c => c.path === '/invites/accept' && c.body.token === 'share-link-xyz')).toBe(true)
})
