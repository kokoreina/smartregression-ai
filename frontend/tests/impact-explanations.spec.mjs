import { test, expect } from '@playwright/test'
import fs from 'node:fs/promises'

const fixtures = JSON.parse(
  await fs.readFile(new URL('./fixtures/repository-upgrade.json', import.meta.url), 'utf8'),
)
const projectId = '11111111-1111-4111-8111-111111111111'
const commitSha = 'b'.repeat(40)
const baseSha = 'a'.repeat(40)
const jobId = '22222222-2222-4222-8222-222222222222'
const url = `/app/projects/${projectId}?section=explorer&mode=dependencies&commit=${commitSha}`

function buildRichImpact() {
  const rich = structuredClone(fixtures.impact)
  rich.target = commitSha
  rich.base = baseSha
  rich.source_roots = ['backend/src']
  rich.changes = [
    {
      path: 'backend/src/app/auth.py',
      change: 'modified',
      added_lines: 18,
      removed_lines: 2,
      changed_symbols: [
        {
          name: 'AuthService.link_github',
          kind: 'method',
          change: 'modified',
          line_start: 40,
          line_end: 58,
        },
      ],
      diff_excerpt: [
        '@@ -40,2 +40,6 @@',
        '+    def link_github(self, user_id, login):',
        '+        return self.store.set_github(user_id, login)',
      ],
      diff_truncated: false,
      direct_dependents: [
        'backend/src/app/routes/auth.py',
        'backend/tests/unit/test_github_oauth.py',
        'backend/src/app/adapters/account_mail.py',
      ],
      indirect_dependents: ['backend/src/app/services/report_service.py'],
      indirect_chains: {
        'backend/src/app/services/report_service.py': [
          'backend/src/app/auth.py',
          'backend/src/app/storage/schema.py',
          'backend/src/app/storage/store_0.py',
          'backend/src/app/services/report_service.py',
        ],
      },
      direct_impact_count: 3,
      indirect_impact_count: 1,
    },
  ]
  rich.edge_facts = [
    {
      source_path: 'backend/src/app/auth.py',
      target_path: 'backend/src/app/routes/auth.py',
      line: 3,
      imported_symbols: ['AuthService'],
      snippet: 'from app.auth import AuthService',
    },
    {
      source_path: 'backend/src/app/auth.py',
      target_path: 'backend/src/app/adapters/account_mail.py',
      line: 9,
      imported_symbols: ['MailDeliveryError'],
      snippet: 'from app.auth import MailDeliveryError',
    },
    {
      source_path: 'backend/src/app/storage/store_0.py',
      target_path: 'backend/src/app/services/report_service.py',
      line: 4,
      imported_symbols: ['query_0'],
      snippet: 'from app.storage.store_0 import query_0',
    },
  ]
  rich.impact.changed = ['backend/src/app/auth.py']
  rich.impact.direct = [
    'backend/src/app/routes/auth.py',
    'backend/tests/unit/test_github_oauth.py',
    'backend/src/app/adapters/account_mail.py',
  ]
  rich.impact.indirect = ['backend/src/app/services/report_service.py']
  rich.impact.paths = {
    'backend/src/app/auth.py': ['backend/src/app/auth.py'],
    'backend/src/app/routes/auth.py': [
      'backend/src/app/auth.py',
      'backend/src/app/routes/auth.py',
    ],
    'backend/tests/unit/test_github_oauth.py': [
      'backend/src/app/auth.py',
      'backend/tests/unit/test_github_oauth.py',
    ],
    'backend/src/app/adapters/account_mail.py': [
      'backend/src/app/auth.py',
      'backend/src/app/adapters/account_mail.py',
    ],
    'backend/src/app/services/report_service.py': [
      'backend/src/app/auth.py',
      'backend/src/app/storage/schema.py',
      'backend/src/app/storage/store_0.py',
      'backend/src/app/services/report_service.py',
    ],
  }
  rich.hub_paths = [
    {
      path: 'backend/src/app/storage/schema.py',
      role_label: 'Lưu trữ CSDL',
      dependent_count: 7,
      summary: 'Cầu nối trung tâm (Lưu trữ CSDL): có 7 file gián tiếp đi qua schema.py.',
    },
  ]
  rich.impacted_files = [
    {
      path: 'backend/src/app/routes/auth.py',
      source_path: 'backend/src/app/auth.py',
      relation: 'direct',
      distance: 1,
      is_test: false,
      impact_strength: 'high',
      role_label: 'API Endpoint',
      role_category: 'api',
      purpose_summary: 'Định nghĩa HTTP endpoint đăng nhập và liên kết GitHub OAuth.',
      top_symbols: ['auth_router', 'github_oauth_callback'],
      imported_symbols: ['AuthService'],
      matched_changed_symbols: ['AuthService'],
      source_changed_symbols: ['AuthService.link_github'],
      reason_text:
        'Nhập trực tiếp AuthService từ auth.py — trùng với thành phần vừa thay đổi. Được tham chiếu tại 1 vị trí trong thân file.',
      suggested_check: 'Ưu tiên rà soát các chỗ dùng AuthService (tham số, kiểu trả về, ngoại lệ).',
      evidence_line: 3,
      evidence_context: [
        { line: 1, text: '"""HTTP routes for authentication."""', highlighted: false },
        { line: 2, text: 'from fastapi import APIRouter', highlighted: false },
        { line: 3, text: 'from app.auth import AuthService', highlighted: true },
        { line: 4, text: '', highlighted: false },
        { line: 5, text: 'def github_oauth_callback(svc: AuthService):', highlighted: false },
      ],
      usage_lines: [
        {
          line: 6,
          symbol: 'AuthService',
          enclosing_scope: 'github_oauth_callback',
          snippet: 'return svc.link_github(user_id, login)',
        },
      ],
      hop_steps: [],
      via_hub: null,
    },
    {
      path: 'backend/tests/unit/test_github_oauth.py',
      source_path: 'backend/src/app/auth.py',
      relation: 'direct',
      distance: 1,
      is_test: true,
      impact_strength: 'high',
      role_label: 'Kiểm thử tự động',
      role_category: 'test',
      purpose_summary: 'Bộ kiểm thử tự động gồm: test_link_github.',
      top_symbols: ['test_link_github'],
      imported_symbols: ['AuthService'],
      matched_changed_symbols: ['AuthService'],
      source_changed_symbols: ['AuthService.link_github'],
      reason_text: 'Nhập trực tiếp AuthService từ auth.py — trùng với thành phần vừa thay đổi.',
      suggested_check: 'Ưu tiên chạy lại bộ kiểm thử này để xác minh hành vi của AuthService.',
      evidence_line: 2,
      evidence_context: [
        { line: 1, text: '"""Unit tests for GitHub OAuth."""', highlighted: false },
        { line: 2, text: 'from app.auth import AuthService', highlighted: true },
      ],
      usage_lines: [],
      hop_steps: [],
      via_hub: null,
    },
    {
      path: 'backend/src/app/adapters/account_mail.py',
      source_path: 'backend/src/app/auth.py',
      relation: 'direct',
      distance: 1,
      is_test: false,
      impact_strength: 'low',
      role_label: 'Adapter / Tích hợp ngoài',
      role_category: 'adapter',
      purpose_summary: 'Adapter gửi email xác thực tài khoản qua SMTP.',
      top_symbols: ['GmailMailer'],
      imported_symbols: ['MailDeliveryError'],
      matched_changed_symbols: [],
      source_changed_symbols: ['AuthService.link_github'],
      reason_text:
        'Chỉ import MailDeliveryError từ auth.py; thành phần vừa sửa nằm ở AuthService.link_github. Mức liên quan tĩnh thấp.',
      suggested_check: 'Ưu tiên kiểm tra thấp.',
      evidence_line: 9,
      evidence_context: [
        { line: 8, text: 'import smtplib', highlighted: false },
        { line: 9, text: 'from app.auth import MailDeliveryError', highlighted: true },
        { line: 10, text: '', highlighted: false },
      ],
      usage_lines: [
        {
          line: 14,
          symbol: 'MailDeliveryError',
          enclosing_scope: 'GmailMailer.send',
          snippet: "raise MailDeliveryError('smtp_failed')",
        },
      ],
      hop_steps: [],
      via_hub: null,
    },
    {
      path: 'backend/src/app/services/report_service.py',
      source_path: 'backend/src/app/auth.py',
      relation: 'indirect',
      distance: 3,
      is_test: false,
      impact_strength: 'low',
      role_label: 'Nghiệp vụ / Service',
      role_category: 'service',
      purpose_summary: 'Điều phối tổng hợp báo cáo phân tích cho người dùng.',
      top_symbols: ['run_report'],
      imported_symbols: ['query_0'],
      matched_changed_symbols: [],
      source_changed_symbols: ['AuthService.link_github'],
      reason_text:
        'Ảnh hưởng gián tiếp qua 3 bước từ auth.py (đi qua cầu nối trung tâm schema.py, nơi gom 7 file phụ thuộc).',
      suggested_check: 'Kiểm tra chặng đầu (auth.py → schema.py) trước.',
      evidence_line: 4,
      evidence_context: [
        { line: 3, text: '"""Report orchestration service."""', highlighted: false },
        { line: 4, text: 'from app.storage.store_0 import query_0', highlighted: true },
      ],
      usage_lines: [
        {
          line: 8,
          symbol: 'query_0',
          enclosing_scope: 'run_report',
          snippet: 'return query_0()',
        },
      ],
      hop_steps: [
        {
          step: 1,
          from_path: 'backend/src/app/auth.py',
          to_path: 'backend/src/app/storage/schema.py',
          line: 5,
          imported_symbols: ['add_auth_tables'],
          explanation: 'schema.py nhập add_auth_tables từ auth.py (cầu nối trung tâm — 7 nhánh gián tiếp đi qua).',
          is_hub: true,
        },
        {
          step: 2,
          from_path: 'backend/src/app/storage/schema.py',
          to_path: 'backend/src/app/storage/store_0.py',
          line: 2,
          imported_symbols: ['METADATA'],
          explanation: 'store_0.py nhập METADATA từ schema.py.',
          is_hub: false,
        },
        {
          step: 3,
          from_path: 'backend/src/app/storage/store_0.py',
          to_path: 'backend/src/app/services/report_service.py',
          line: 4,
          imported_symbols: ['query_0'],
          explanation: 'report_service.py nhập query_0 từ store_0.py.',
          is_hub: false,
        },
      ],
      via_hub: 'backend/src/app/storage/schema.py',
    },
  ]
  return rich
}

async function setupRoutes(page, { role = 'owner', initialAi = [] } = {}) {
  const richImpact = buildRichImpact()
  const savedAi = [...initialAi]
  const job = {
    id: jobId,
    project_id: projectId,
    operation: 'changes',
    commit: commitSha,
    base: baseSha,
    status: 'completed',
    phase: 'Đã đọc dữ liệu; kết quả sẵn sàng',
    processed: 4,
    total: 4,
    error_code: null,
    result: { available: true },
  }
  await page.route('**/api/v1/**', async route => {
    const req = route.request()
    const p = new URL(req.url()).pathname.replace('/api/v1', '')
    const send = (json, status = 200) => route.fulfill({ json, status })

    if (p === '/auth/me')
      return send({ id: projectId, display_name: 'Tester', email: 't@example.com', verified: true })
    if (p === '/auth/csrf') return send({ token: 'csrf-tok' })
    if (p === '/capabilities') return send({ local_demo: false })
    if (p === '/chatbot/guide') return send({ introduction: 'Fixture', topics: [], limitations: [] })
    if (p === '/notifications/unread-count') return send({ unread_notifications: 0, pending_invites: 0 })
    if (p === '/projects') return send({ items: [], next_cursor: null })
    if (p === `/projects/${projectId}`)
      return send({
        id: projectId,
        title: 'SmartRegression Demo',
        description: 'Dự án kiểm thử giải thích ảnh hưởng',
        repository_url: 'https://github.com/example/repo',
        version: 1,
        archived: false,
        deleted: false,
        repository_locked: true,
        access_role: role,
      })
    if (p.endsWith('/repository'))
      return send({
        schema_version: '1.0.0',
        repository_url: 'https://github.com/example/repo',
        full_name: 'example/repo',
        default_branch: 'main',
        commits: [
          {
            sha: commitSha,
            message: 'feat: GitHub OAuth verification',
            date: '2026-12-04T12:00:00Z',
            parents: [baseSha],
          },
        ],
      })
    if (p.endsWith('/repository-sync'))
      return send({
        status: 'up_to_date',
        default_branch: 'main',
        latest_commit: commitSha,
        prepared_commit: commitSha,
      })
    if (p.endsWith('/analysis-jobs') && req.method() === 'POST') return send(job, 202)
    if (p.endsWith('/analysis-jobs') && req.method() === 'GET') return send({ items: [job], next_cursor: null })
    if (p.includes('/analysis-jobs/') && p.endsWith('/impact')) return send(richImpact)
    if (p.includes('/analysis-jobs/')) return send(job)
    if (p.endsWith('/impact-explanations') && req.method() === 'GET')
      return send({ items: savedAi })
    if (p.endsWith('/impact-explanations/preview') && req.method() === 'POST') {
      const body = req.postDataJSON()
      const existing = savedAi.find(
        x => x.source_path === body.source_path && x.impacted_path === body.impacted_path,
      )
      return send({
        provider: 'NVIDIA Nemotron',
        model: 'nvidia/nemotron-3.5-lightning-30b-a3b',
        context_hash: 'f'.repeat(64),
        files: [body.source_path, body.impacted_path],
        bytes: 642,
        limitations: ['Chỉ gửi diff ngắn và ngữ cảnh ±3 dòng đã ẩn bí mật.'],
        existing: existing ?? null,
      })
    }
    if (p.endsWith('/impact-explanations') && req.method() === 'POST') {
      const body = req.postDataJSON()
      const created = {
        schema_version: '1.0.0',
        target_commit: body.commit,
        base_commit: body.base ?? null,
        source_path: body.source_path,
        impacted_path: body.impacted_path,
        provider: 'NVIDIA Nemotron',
        model: 'nvidia/nemotron-3.5-lightning-30b-a3b',
        created_at: '2026-12-04T12:45:00Z',
        ai_request_id: '33333333-3333-4333-8333-333333333333',
        role_summary: 'HTTP endpoint điều phối đăng nhập và callback liên kết GitHub OAuth.',
        why_impacted: 'Gọi trực tiếp AuthService.link_github vừa được sửa đổi chữ ký và hành vi.',
        risk_assessment: 'high',
        risk_reason: 'Chạm thẳng vào hàm nghiệp vụ vừa sửa ở tuyến OAuth callback.',
        what_to_test: ['Kiểm thử callback OAuth thành công và trường hợp token hết hạn.'],
        limitations: ['Giải thích AI dựa trên mã nguồn tĩnh, chưa chạy test thực tế.'],
        evidence_paths: [body.source_path, body.impacted_path],
      }
      savedAi.unshift(created)
      return send(created)
    }
    if (p.includes('/diagrams/')) return send(richImpact.diagram)
    if (p.endsWith('/source'))
      return send({
        commit: commitSha,
        path: 'backend/src/app/routes/auth.py',
        line_start: 1,
        line_end: 6,
        content: 'from app.auth import AuthService\ndef github_oauth_callback(svc): pass',
      })
    return send({ code: 'not_found' }, 404)
  })
}

test('Phase 1 prioritized groups, ImpactInspector context preservation, Hub filter, and Phase 2 Owner AI auto-save', async ({ page }) => {
  await setupRoutes(page, { role: 'owner' })
  await page.goto(url)
  await page.getByRole('button', { name: 'Xem thay đổi và ảnh hưởng', exact: true }).click()

  // Action summary bar guides fresher devs immediately & auto-selects highest-impact changed file
  await expect(page.locator('.repo-action-summary')).toContainText('Bắt đầu từ đâu với commit này?')
  await expect(page.locator('.repo-action-summary')).toContainText('1 file mã nguồn')
  await expect(page.locator('.repo-action-summary')).toContainText('1 file test')
  await expect(page.getByRole('button', { name: /Copy lệnh chạy test ưu tiên/ })).toBeVisible()

  // Direct column has 3 prioritized groups: high priority open, priority tests separate, low noise collapsed
  const columns = page.locator('.repo-impact-columns')
  await expect(columns).toContainText('Chạm hàm/lớp vừa sửa — ưu tiên kiểm tra (1)')
  await expect(columns).toContainText('Test nên chạy lại trước (1)')
  await expect(columns).toContainText('Chỉ import cùng file — ưu tiên thấp (1)')
  await expect(columns).toContainText('API Endpoint')
  await expect(columns).toContainText('Định nghĩa HTTP endpoint đăng nhập')

  // Low-priority account_mail.py is collapsed by default, opens grouped by unchanged symbol
  await expect(page.getByText('Adapter gửi email xác thực tài khoản qua SMTP.')).not.toBeVisible()
  await page.getByText('Chỉ import cùng file — ưu tiên thấp (1)').click()
  await expect(columns).toContainText('Chỉ dùng MailDeliveryError (không bị sửa)')
  await expect(page.getByText('Adapter gửi email xác thực tài khoản qua SMTP.')).toBeVisible()

  // Compact searchable import evidence table shows inline import snippet directly
  const evidenceDetails = page.locator('.repo-proof-details')
  await evidenceDetails.locator('summary').click()
  await expect(evidenceDetails).toContainText('from app.auth import AuthService')
  await expect(evidenceDetails).toContainText('Xem ±5 dòng')
  await evidenceDetails.locator('summary').click()

  // Hub filter in indirect column hides and restores hub-routed files
  await expect(columns).toContainText('backend/src/app/services/report_service.py')
  await page.getByRole('button', { name: /Ẩn nhánh qua schema\.py/ }).click()
  await expect(columns).not.toContainText('backend/src/app/services/report_service.py')
  await page.getByRole('button', { name: /Hiện nhánh qua schema\.py/ }).click()
  await expect(columns).toContainText('backend/src/app/services/report_service.py')

  // Open indirect 3-hop file in ImpactInspector -> Stepper + Hub warning pill visible
  await columns.getByRole('button', { name: /report_service\.py/ }).click()
  const inspector = page.locator('.impact-inspector')
  await expect(inspector).toContainText('Chuỗi lan truyền từng chặng (3 bước)')
  await expect(inspector).toContainText('Cầu nối trung tâm (Hub)')
  await expect(inspector).toContainText('from app.storage.store_0 import query_0')

  // Back button restores changed-file diff without losing left sidebar selection
  await page.getByRole('button', { name: /Quay lại diff của auth\.py/ }).click()
  await expect(page.locator('.repo-diff-card')).toContainText('AuthService.link_github')

  // Inspect high-priority direct file -> symbol compare, ±3 line context, usage lines & Owner Phase 2 AI
  await columns.getByRole('button', { name: /routes\/auth\.py/ }).click()
  await expect(inspector).toContainText('Ưu tiên cao · Chạm hàm/lớp vừa sửa')
  await expect(inspector).toContainText('from app.auth import AuthService')
  await expect(inspector).toContainText('github_oauth_callback')

  // Owner triggers Phase 2 AI Consent Preview -> checkbox gates confirm -> auto-saves
  await page.getByRole('button', { name: /Nhờ AI giải thích sâu mối liên hệ này/ }).click()
  const dialog = page.locator('dialog.impact-ai-dialog')
  await expect(dialog).toBeVisible()
  await expect(dialog).toContainText('NVIDIA Nemotron')
  const confirmBtn = dialog.getByRole('button', { name: /Xác nhận tạo & tự động lưu cho nhóm/ })
  await expect(confirmBtn).toBeDisabled()
  await dialog.getByLabel(/Tôi đồng ý gửi tên file/).check()
  await expect(confirmBtn).toBeEnabled()
  await confirmBtn.click()

  await expect(inspector).toContainText('Đã tự động lưu · NVIDIA Nemotron')
  await expect(inspector).toContainText('Kiểm thử callback OAuth thành công')

  // Returning to list shows saved AI pill on the card
  await page.getByRole('button', { name: /Quay lại diff của auth\.py/ }).click()
  await expect(columns).toContainText('✨ AI đã lưu')
})

test('Member reads shared auto-saved AI explanation and cannot see Owner AI trigger', async ({ page }) => {
  await setupRoutes(page, {
    role: 'member',
    initialAi: [
      {
        schema_version: '1.0.0',
        target_commit: commitSha,
        base_commit: baseSha,
        source_path: 'backend/src/app/auth.py',
        impacted_path: 'backend/src/app/routes/auth.py',
        provider: 'NVIDIA Nemotron',
        model: 'nvidia/nemotron-3.5-lightning-30b-a3b',
        created_at: '2026-12-04T12:45:00Z',
        ai_request_id: null,
        role_summary: 'HTTP endpoint điều phối đăng nhập và callback liên kết GitHub OAuth.',
        why_impacted: 'Gọi trực tiếp AuthService.link_github vừa được sửa.',
        risk_assessment: 'high',
        risk_reason: 'Tác động trực tiếp đến tuyến OAuth.',
        what_to_test: ['Chạy lại test OAuth callback.'],
        limitations: ['Giải thích tĩnh.'],
        evidence_paths: ['backend/src/app/auth.py', 'backend/src/app/routes/auth.py'],
      },
    ],
  })
  await page.goto(url)
  await page.getByRole('button', { name: 'Xem thay đổi và ảnh hưởng', exact: true }).click()
  await page.locator('.repo-change-list').getByRole('button', { name: /auth\.py/ }).click()

  // Member reads pre-saved AI explanation on routes/auth.py
  await page.locator('.repo-impact-columns').getByRole('button', { name: /routes\/auth\.py/ }).click()
  await expect(page.locator('.impact-inspector')).toContainText('Đã tự động lưu · NVIDIA Nemotron')
  await expect(page.locator('.impact-inspector')).toContainText('Chạy lại test OAuth callback.')

  // On unanalyzed report_service.py, Member does NOT see Owner AI generate button
  await page.getByRole('button', { name: /Quay lại diff của auth\.py/ }).click()
  await page.locator('.repo-impact-columns').getByRole('button', { name: /report_service\.py/ }).click()
  await expect(page.getByRole('button', { name: /Nhờ AI giải thích sâu/ })).toHaveCount(0)
  await expect(page.locator('.impact-inspector')).toContainText('Chủ dự án có thể tạo bản giải thích AI')
})

test('instant cache auto-load, scoped watch filter, and 2-way impact acknowledgement', async ({ page }) => {
  const richImpact = buildRichImpact()
  let currentAck = null
  const ackCalls = []

  await setupRoutes(page, { role: 'member' })
  // Override /changes/cached and /commits/.../impact-status & /impact-ack for this test
  await page.route(`**/api/v1/projects/${projectId}/changes/cached*`, route =>
    route.fulfill({
      status: 200,
      json: {
        schema_version: '1.0.0',
        available: true,
        job: {
          id: jobId,
          project_id: projectId,
          operation: 'changes',
          commit: commitSha,
          base: baseSha,
          status: 'completed',
          phase: 'Đã đọc dữ liệu; kết quả sẵn sàng',
          processed: 4,
          total: 4,
          error_code: null,
          result: { available: true },
        },
        impact: richImpact,
      },
    }),
  )
  await page.route(`**/api/v1/projects/${projectId}/commits/${commitSha}/impact-status*`, route =>
    route.fulfill({
      status: 200,
      json: {
        schema_version: '1.0.0',
        project_id: projectId,
        target_commit: commitSha,
        my_watch_paths: ['backend/src/app/routes'],
        my_ack: currentAck,
        affected_members: [
          {
            user_id: projectId,
            display_name: 'An',
            github_login: 'an_dev',
            avatar_url: null,
            role: 'member',
            is_author: false,
            matched_watch_paths: ['backend/src/app/routes'],
            impacted_files: ['backend/src/app/routes/auth.py'],
            high_count: 1,
            medium_count: 0,
            test_count: 0,
            reason: 'impact_propagation',
            ack_status: currentAck?.status ?? null,
            ack_note: currentAck?.note ?? '',
            ack_updated_at: currentAck?.updated_at ?? null,
          },
        ],
        unaffected_member_count: 2,
      },
    }),
  )
  await page.route(`**/api/v1/projects/${projectId}/commits/${commitSha}/impact-ack`, route => {
    const body = route.request().postDataJSON()
    ackCalls.push(body)
    currentAck = {
      user_id: projectId,
      display_name: 'An',
      github_login: 'an_dev',
      status: body.status,
      note: body.note ?? '',
      matched_watch_paths: ['backend/src/app/routes'],
      updated_at: '2026-12-05T00:30:00Z',
    }
    return route.fulfill({ status: 200, json: currentAck })
  })

  // Navigate directly with scope_mode=mine (as from Notification Bell) WITHOUT clicking "Xem thay đổi và ảnh hưởng"
  await page.goto(`${url}&scope_mode=mine`)

  // Instant cache load pill & scoped results appear automatically
  await expect(page.locator('.repo-cache-pill')).toContainText('Đã tải từ dữ liệu đã lưu')
  await expect(page.locator('.repo-team-impact-card')).toContainText('backend/src/app/routes')
  await expect(page.locator('.repo-impact-columns')).toContainText('backend/src/app/routes/auth.py')
  // Unwatched file account_mail.py is filtered out in scope_mode=mine
  await expect(page.locator('.repo-impact-columns')).not.toContainText('account_mail.py')

  // Submit 2-way acknowledgement -> updates teammate card live
  await page.getByRole('button', { name: /Đã kiểm tra — Vùng của tôi an toàn/ }).click()
  await expect(page.locator('.repo-team-impact-card')).toContainText('Bạn đã xác nhận an toàn')
  await expect(page.locator('.repo-affected-grid')).toContainText('Đã kiểm tra an toàn')
  expect(ackCalls).toHaveLength(1)
  expect(ackCalls[0].status).toBe('verified_safe')
})

for (const theme of ['light', 'dark']) {
  test(`no horizontal overflow in ${theme} theme across desktop and mobile`, async ({ page }) => {
    await setupRoutes(page, { role: 'owner' })
    await page.addInitScript(t => localStorage.setItem('smartregression.theme', t), theme)
    await page.goto(url)
    await page.getByRole('button', { name: 'Xem thay đổi và ảnh hưởng', exact: true }).click()
    await page.locator('.repo-change-list').getByRole('button', { name: /auth\.py/ }).click()
    await page.locator('.repo-impact-columns').getByRole('button', { name: /routes\/auth\.py/ }).click()
    for (const width of [1440, 768, 390]) {
      await page.setViewportSize({ width, height: 1000 })
      const ok = await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)
      expect(ok).toBe(true)
    }
  })
}

test('unmerged open Pull Request can be selected and analyzed with PR base_sha -> head_sha before merge', async ({ page }) => {
  const prHead = '9'.repeat(40)
  const prBase = commitSha
  const prJobId = '99999999-9999-4999-8999-999999999999'
  const prImpact = { ...buildRichImpact(), base: prBase, target: prHead }
  const prJob = {
    schema_version: '1.0.0',
    id: prJobId,
    project_id: projectId,
    operation: 'changes',
    commit: prHead,
    base: prBase,
    status: 'completed',
    phase: 'Đã đọc dữ liệu; kết quả sẵn sàng',
    processed: 10,
    total: 10,
    result: prImpact,
    created_at: '2026-12-05T03:30:00Z',
    updated_at: '2026-12-05T03:30:05Z',
  }
  const createdJobs = []
  const cachedQueries = []
  await page.route('**/api/v1/**', async route => {
    const req = route.request()
    const u = new URL(req.url())
    const p = u.pathname.replace('/api/v1', '')
    const send = (json, status = 200) => route.fulfill({ json, status })
    if (p === '/capabilities') return send({ local_demo: false })
    if (p === '/auth/csrf') return send({ token: 'fixture-csrf' })
    if (p === '/auth/me')
      return send({ id: projectId, email: 'owner@example.com', display_name: 'Owner', verified: true })
    if (p === '/notifications/unread-count')
      return send({ schema_version: '1.0.0', unread_notifications: 0, pending_invites: 0, total_badge: 0, focus_unread: 0 })
    if (p === `/projects/${projectId}`)
      return send({
        schema_version: '1.0.0',
        id: projectId,
        title: 'SmartRegression AI',
        description: '',
        repository_url: 'https://github.com/example/repo',
        version: 1,
        archived: false,
        deleted: false,
        repository_locked: true,
        access_role: 'owner',
      })
    if (p.endsWith('/repository-sync'))
      return send({
        schema_version: '1.0.0',
        cache_status: 'fresh',
        last_success_at: '2026-12-05T03:30:00Z',
        prepared_commit: prBase,
        repository: {
          schema_version: '1.0.0',
          repository_url: 'https://github.com/example/repo',
          full_name: 'example/repo',
          default_branch: 'main',
          commits: [
            { sha: prBase, message: 'Merge pull request #78', date: '2026-12-05T00:00:00Z', parents: [baseSha] },
          ],
          open_pull_requests: [
            {
              number: 79,
              title: 'feat(ui,impact): Emerald Delta Prism home/dashboard/auth UI',
              head_sha: prHead,
              base_sha: prBase,
              head_ref: 'feat/impact-explanations-and-ai-insights',
              base_ref: 'main',
              updated_at: '2026-12-05T03:21:00Z',
              draft: false,
              author_login: 'KaiTrann',
              html_url: 'https://github.com/example/repo/pull/79',
            },
          ],
        },
      })
    if (p.endsWith('/changes/cached')) {
      cachedQueries.push({ commit: u.searchParams.get('commit'), base: u.searchParams.get('base') })
      return send({ schema_version: '1.0.0', available: false, job: null, impact: null })
    }
    if (p.endsWith('/analysis-jobs') && req.method() === 'POST') {
      const body = req.postDataJSON()
      createdJobs.push(body)
      return send({ ...prJob, commit: body.commit, base: body.base }, 202)
    }
    if (p.includes(`/analysis-jobs/${prJobId}/impact`))
      return send(prImpact)
    if (p.includes(`/analysis-jobs/${prJobId}`))
      return send(prJob)
    if (p.endsWith('/impact-explanations')) return send({ items: [] })
    if (p.includes('/impact-status'))
      return send({ schema_version: '1.0.0', commit: prHead, base: prBase, my_watch_paths: [], affected_members: [], unaffected_member_count: 0 })
    if (p.includes('/diagrams/')) return send(prImpact.diagram)
    return send({ code: 'not_found' }, 404)
  })

  await page.goto(url)
  // Sync banner shortcut & open PR quick-pick chip are visible
  await expect(page.locator('.repository-sync-pr-btn')).toContainText('1 PR đang mở')
  await expect(page.locator('.repo-open-prs')).toContainText('PR #79')
  await expect(page.getByLabel('10 phiên bản gần nhất').locator('optgroup[label*="Pull Requests"] option')).toHaveCount(1)

  // Click PR #79 quick-pick chip
  await page.locator('.repo-pr-chip', { hasText: 'PR #79' }).click()
  await expect(page.locator('.repo-pr-banner')).toContainText('PR #79 · Đang mở · Chưa merge')
  await expect(page.locator('.repo-pr-banner')).toContainText('feat/impact-explanations-and-ai-insights')
  await expect(page.locator('.repo-pr-ext-link')).toHaveAttribute('href', 'https://github.com/example/repo/pull/79')

  // Trigger PR impact check -> backend receives BOTH head_sha and base_sha
  await page.getByRole('button', { name: 'Kiểm tra ảnh hưởng PR #79', exact: true }).click()
  await expect(page.locator('.repo-pair')).toContainText(`${prBase.slice(0, 10)} → ${prHead.slice(0, 10)}`)
  expect(createdJobs).toHaveLength(1)
  expect(createdJobs[0].commit).toBe(prHead)
  expect(createdJobs[0].base).toBe(prBase)
  expect(cachedQueries.some(q => q.commit === prHead && q.base === prBase)).toBe(true)
})
