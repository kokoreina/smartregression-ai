import { test, expect } from '@playwright/test'

const project = '11111111-1111-4111-8111-111111111111'
const thread = '22222222-2222-4222-8222-222222222222'
const commit = 'a'.repeat(40)
const old = 'b'.repeat(40)
const root = `/projects/${project}/assistant`
const pageUrl = `/app/projects/${project}?section=assistant`
const date = '2026-11-19T00:00:00Z'
const proof = { id: 'proof-1', commit, path: 'app.py', kind: 'source_range', line_start: 1, line_end: 2, source_kind: 'git', overlay_digest: null }
const coverage = { status: 'partial', analyzed_files: ['app.py', 'billing.py'], unsupported_files: ['README.md'], unparsed_files: [] }
const reply = { schema_version: '1.0.0', commit, kind: 'overview', summary: 'DEMO: Hai file Python và tài liệu dự án được đối chiếu theo commit.', facts: [{ text: 'DEMO: app.py import billing.py.', evidence: [proof] }], coverage, limitations: ['Quan hệ tĩnh chưa chứng minh hành vi khi chạy.'], excerpts: [{ commit, path: 'app.py', line_start: 1, line_end: 2, content: 'import billing\nbilling.invoice()' }] }

async function fixture(page, options = {}) {
  const calls = { messages: [], previews: [], watches: [], threads: [], checks: 0 }
  let threads = []
  let messages = []
  let watch = null
  const notification = { schema_version: '1.0.0', id: '33333333-3333-4333-8333-333333333333', created_at: date, read_at: null, report: { schema_version: '1.0.0', base: old, target: commit, config_digest: 'c'.repeat(64), branch: 'main', changes: [{ path: 'billing.py', change: 'modified' }], scope: ['app.py'], scope_impacts: [{ path: 'app.py', relationship: 'direct', chain: ['billing.py', 'app.py'], evidence: [proof] }], impacts_truncated: false, base_coverage: coverage, target_coverage: coverage, limitations: ['Chưa tìm thấy liên hệ không đồng nghĩa không ảnh hưởng.'] } }
  await page.route('**/api/v1/**', async route => {
    const request = route.request()
    const path = new URL(request.url()).pathname.replace('/api/v1', '')
    const respond = (json, status = 200) => route.fulfill({ status, json })
    if (path === '/capabilities') return respond({ local_demo: false })
    if (path === '/auth/me') return respond({ id: project, email: 'fixture@example.com', display_name: 'Kiểm thử · DEMO', verified: true })
    if (path === '/projects') return respond({items:[{id:project,title:'Dự án kiểm thử',repository_url:'https://github.com/example/fixture',archived:false}],next_cursor:null})
    if (path === '/auth/csrf') return respond({ token: 'synthetic-only-csrf' })
    if (path === `/projects/${project}`) return respond({ id: project, title: 'Trợ lý repository · DEMO', repository_url: 'https://github.com/example/fixture', description: 'Synthetic browser fixture', archived: false, version: 1, created_at: date, updated_at: date })
    if (path.endsWith('/repository')) return respond({ repository_url: 'https://github.com/example/fixture', full_name: 'example/fixture', default_branch: 'main', commits: [{ sha: commit, message: 'DEMO', date }] })
    if (path === `${root}/overview`) return options.overviewError ? respond({ code: 'github_rate_limit' }, 422) : respond(reply)
    if (path === `${root}/threads`) {
      if (request.method() === 'POST') { const body = request.postDataJSON(); calls.threads.push(body); const value = { id: `22222222-2222-4222-8222-${String(threads.length + 1).padStart(12, '0')}`, project_id: project, commit: body.commit, config_digest: 'c'.repeat(64), title: body.title, created_at: date }; threads = [value, ...threads]; return respond(value) }
      return respond(threads)
    }
    if (path.endsWith('/preview')) { calls.previews.push(request.postDataJSON()); return respond(reply) }
    if (path.endsWith('/messages')) {
      if (request.method() === 'POST') {
        const body = request.postDataJSON(); calls.messages.push(body)
        if (options.quota && body.use_llm) return respond({ code: 'ai_quota_exhausted' }, 409)
        const ai = body.use_llm ? { id: thread, run_id: null, scope_key: `${commit}:thread:${thread}`, context_hash: 'c'.repeat(64), provenance: { observations: [proof] }, status: 'completed', action: body.action, created_at: date, finished_at: date, result: { status: 'completed', model: 'gemini-3.8-flash', data: { summary: 'DEMO: Gemini giải thích quan hệ import đã cung cấp.', findings: [{ path: 'app.py', explanation: 'DEMO: cần xem hợp đồng invoice.', evidence_ids: [proof.id] }], limitations: ['Chưa chạy test.'] } } } : null
        if (ai && options.unavailable) { ai.status = 'failed'; ai.result = { status: 'failed', error_code: 'provider_unavailable' }; ai.provenance = { observations: [proof], requested_model: 'gemini-3.8-flash', attempt: 3 } }
        if (ai && options.fallback && body.allow_model_fallback) { ai.result.model = 'gemini-3.5-flash-lite'; ai.provenance = { observations: [proof], requested_model: 'gemini-3.5-flash-lite', attempt: 3 } }
        const value = { id: `44444444-4444-4444-8444-${String(messages.length).padStart(12, '0')}`, thread_id: path.split('/threads/')[1].split('/')[0], question: body.question, reply: { ...reply, kind: body.action === 'overview' ? 'overview' : body.action === 'changes' ? 'changes' : 'search' }, ai, created_at: date }
        messages.push(value); return respond(value)
      }
      return respond(messages.filter(value => value.thread_id === path.split('/threads/')[1].split('/')[0]))
    }
    if (path === `${root}/watch`) {
      if (request.method() === 'PUT') { const body = request.postDataJSON(); calls.watches.push(body); watch = { ...body, version: body.version + 1, last_commit: commit, checked_at: date, next_check_at: date, pending: false, error_code: null } }
      return respond(watch)
    }
    if (path === `${root}/check`) { calls.checks++; return respond({ ...watch, pending: true }, 202) }
    if (path === `${root}/notifications`) return respond(options.notifications ? [notification] : [])
    if (path.endsWith('/read')) { notification.read_at = date; return route.fulfill({ status: 204 }) }
    return respond({ code: 'fixture_route_not_found' }, 404)
  })
  return calls
}


// The legacy assistant page now opens the shared chat. Legacy API contracts remain
// covered by PostgreSQL/API suites; these checks cover their new UI entrypoints.
test('old assistant URL opens the shared chat instead of a second assistant', async ({page}) => {
 await fixture(page); await page.goto(pageUrl)
 await expect(page.getByRole('heading',{name:'Trợ lý dự án',exact:true})).toBeVisible()
 await expect(page.locator('.assistant-main')).toHaveCount(0)
 await expect(page.getByRole('button',{name:'Hỏi về dự án',exact:true})).toHaveCount(0)
 await expect(page.getByLabel('Dự án',{exact:true})).toHaveValue(project)
})
async function settings(page, options={}) {
 const calls=await fixture(page,options);await page.goto(`/app/projects/${project}?section=settings`)
 await page.getByText('Công cụ nâng cao',{exact:true}).click();return calls
}
test('advanced watch retains explicit file scope and optimistic version',async({page})=>{
 const calls=await settings(page);await page.getByLabel('Đường dẫn cần theo dõi, mỗi dòng một mục').fill('app.py\nsrc')
 await page.getByRole('button',{name:'Lưu theo dõi',exact:true}).click()
 await expect(page.getByRole('status')).toContainText('Đã lưu lựa chọn theo dõi')
 expect(calls.watches[0].paths).toEqual(['app.py','src']);expect(calls.watches[0].version).toBe(0)
})
test('automatic watch remains an explicit choice',async({page})=>{
 const calls=await settings(page);await page.getByLabel('Tự kiểm tra thay đổi định kỳ').check()
 await page.getByRole('button',{name:'Lưu theo dõi',exact:true}).click()
 await expect.poll(()=>calls.watches.length).toBe(1)
 expect(calls.watches[0].automatic).toBe(true);expect(calls.watches[0].interval_seconds).toBe(600)
})
test('notification keeps dependency paths and genuine 204 read acknowledgement',async({page})=>{
 await settings(page,{notifications:true});await page.getByText(/Thay đổi đã phát hiện/).click()
 await expect(page.getByText(/1 chưa đọc/)).toBeVisible()
 await page.getByText('Những file có thể cần kiểm tra lại',{exact:true}).click()
 await expect(page.locator('.tracking-notification')).toContainText('billing.py')
 await expect(page.locator('.tracking-notification')).toContainText('không có nghĩa là chắc chắn')
 await page.getByRole('button',{name:'Đánh dấu đã đọc'}).click()
 await expect(page.getByText(/0 chưa đọc/)).toBeVisible()
})
for (const theme of ['light','dark']) test(`advanced tools and chat fit small screens in ${theme}`,async({page})=>{
 await page.addInitScript(theme=>localStorage.setItem('smartregression.theme',theme),theme)
 await settings(page,{notifications:true})
 for(const width of [1440,1024,768,390,320]){await page.setViewportSize({width,height:1000});expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBe(true)}
})
