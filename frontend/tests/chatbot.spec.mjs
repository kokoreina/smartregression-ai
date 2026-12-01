import { test, expect } from '@playwright/test'

test.use({ launchOptions: { executablePath: process.env.SMARTREGRESSION_TEST_CHROMIUM } })
const project = '11111111-1111-4111-8111-111111111111'
const sha = 'a'.repeat(40)
const proof = { id: 'proof-1', commit: sha, path: 'leaf.py', kind: 'source_range', line_start: 1, line_end: 2 }
const reply = { commit: sha, kind: 'search', summary: 'DEMO: Giả sử sửa leaf.py: 1 trực tiếp, 1 gián tiếp.', facts: [{ text: 'DEMO: middle.py import leaf.py', evidence: [proof] }], coverage: { status: 'complete', analyzed_files: ['leaf.py', 'middle.py', 'app.py'], unparsed_files: [], unsupported_files: [] }, limitations: ['DEMO: Chưa chạy test.'], excerpts: [{ path: 'leaf.py', commit: sha, line_start: 1, line_end: 2, content: 'def work():\n    return 1' }] }
async function fixture(page, { guest = false, quota = false, unavailable = false, authGate = null } = {}) {
  const calls = []
  await page.route('**/api/v1/**', async route => {
    const request = route.request()
    const path = new URL(request.url()).pathname.replace('/api/v1', '')
    const send = (json, status = 200) => route.fulfill({ json, status })
    if (path === '/capabilities') return send({ local_demo: false })
    if (path === '/auth/me') { if (authGate) await authGate; return guest ? send({ code: 'authentication_required' }, 401) : send({ id: project, display_name: 'DEMO chatbot', email: 'demo@example.com', verified: true }) }
    if (path === '/auth/csrf') return send({ token: 'synthetic-csrf' })
    if (path === '/chatbot/guide') return send({ schema_version: '1.0.0', introduction: 'SmartRegression giúp hiểu repository và ảnh hưởng tiềm năng. DEMO hướng dẫn.', model: 'gemini-3.8-flash', topics: [{ id: 'start', title: 'Tạo dự án', text: 'Vào Dự án, thêm GitHub public.', route: '/app/projects' }, { id: 'reports', title: 'Xuất báo cáo', text: 'Mở báo cáo JSON ở Báo cáo đã lưu.', route: '/reports' }], limitations: [] })
    if (path === '/projects') return send({ items: [{ id: project, title: 'DEMO repo', repository_url: 'https://github.com/example/demo', archived: false }] })
    if (path === '/usage') return send({can_request:true,available_calls:10})
    if (path.endsWith('/overview')) return send(reply)
    if (path.endsWith('/threads')) return send({ id: project, project_id: project, commit: sha, config_digest: 'c'.repeat(64), title: 'DEMO' })
    if (path.endsWith('/preview')) return send(reply)
    if (path.endsWith('/messages') && request.method() === 'POST') {
      const body = request.postDataJSON(); calls.push(body)
      if (quota) return send({ code: 'ai_quota_exhausted' }, 403)
      return send({ id: project, thread_id: project, question: body.question, reply, ai: body.use_llm ? { status: unavailable ? 'failed' : 'completed', result: unavailable ? { status: 'failed', error_code: 'provider_unavailable' } : { status: 'completed', model: 'gemini-3.8-flash', data: { summary: 'DEMO: Gemini giải thích ảnh hưởng đã có bằng chứng.', findings: [{ path: 'leaf.py', explanation: 'DEMO: quan hệ tĩnh cần đối chiếu.', evidence_ids: ['proof-1'] }], limitations: [] } } } : null })
    }
    return send({ code: 'fixture_not_found' }, 404)
  })
  await page.goto('/reports')
  await page.getByRole('button', { name: 'Mở chatbot hỗ trợ' }).click()
  await expect(page.getByRole('region', { name: 'Chatbot SmartRegression' })).toBeVisible()
  return calls
}

test('guest cannot chat; fixed product help remains readable and Escape returns focus', async ({ page }) => {
  const calls = await fixture(page, { guest: true })
  await expect(page.getByLabel('Câu hỏi', { exact: true })).toBeDisabled()
  await page.getByText('Hướng dẫn sử dụng cố định', {exact:true}).click()
  await expect(page.getByRole('link',{name:'Tạo dự án',exact:true})).toBeVisible()
  expect(calls).toHaveLength(0)
  await expect(page.getByRole('checkbox', { name: /Dùng Gemini/ })).toBeDisabled()
  await page.getByRole('button',{name:'Phóng to chatbot'}).focus(); await page.keyboard.press('Escape')
  await expect(page.getByRole('region', { name: 'Chatbot SmartRegression' })).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Mở chatbot hỗ trợ' })).toBeFocused()
})

test('chat stays open while a delayed guest session check completes', async ({ page }) => {
  let release
  const gate = new Promise(resolve => { release = resolve })
  try {
    const calls = await fixture(page, { guest: true, authGate: gate })
    release()
    await expect(page.getByRole('checkbox', { name: /Dùng Gemini/ })).toBeDisabled()
    await expect(page.getByLabel('Câu hỏi', {exact:true})).toBeDisabled()
    await expect(page.getByRole('region',{name:'Chatbot SmartRegression'})).toBeVisible()
    expect(calls).toHaveLength(0)
  } finally { release() }
})

test('Gemini chat uses chosen project and metadata consent without source by default', async ({ page }) => {
  const calls = await fixture(page)
  await page.getByLabel('Dự án cho chatbot').selectOption(project)
  await page.getByLabel('Nội dung', { exact: true }).selectOption('repository')
  await page.getByLabel('Câu hỏi', { exact: true }).fill('Sửa leaf.py ảnh hưởng gì?')
  await page.getByRole('checkbox', { name: /Dùng Gemini/ }).check()
  await page.getByRole('button', { name: 'Hỏi Gemini', exact: true }).click()
  await expect(page.locator('.chatbot-turn')).toContainText('Gemini · gemini-3.8-flash')
  expect(calls).toHaveLength(1)
  expect(calls[0].allow_metadata_egress).toBe(true)
  expect(calls[0].allow_model_fallback).toBe(true)
  expect(calls[0].allow_excerpt_egress).toBe(false)
  expect(calls[0].excerpts).toEqual([])
  await expect(page.locator('.chatbot-answer a').first()).toHaveAttribute('href', new RegExp(`commit=${sha}.*path=leaf.py`))
})

test('fallback is disclosed, can be disabled and resets with project scope', async ({ page }) => {
  const calls = await fixture(page)
  await page.getByLabel('Dự án cho chatbot').selectOption(project)
  await page.getByLabel('Câu hỏi', { exact: true }).fill('Giải thích leaf.py')
  await page.getByRole('checkbox', { name: /Dùng Gemini/ }).check()
  const fallback = page.getByRole('checkbox', { name: /Cho phép dùng Gemini/ })
  await expect(fallback).toBeChecked()
  await fallback.uncheck()
  await page.getByRole('button', { name: 'Hỏi Gemini', exact: true }).click()
  await expect(page.locator('.chatbot-turn')).toHaveCount(1)
  expect(calls[0].allow_model_fallback).toBe(false)
  await page.getByLabel('Dự án cho chatbot').selectOption('')
  await page.getByLabel('Dự án cho chatbot').selectOption(project)
  await page.getByRole('checkbox', { name: /Dùng Gemini/ }).check()
  await expect(page.getByRole('checkbox', { name: /Cho phép dùng Gemini/ })).toBeChecked()
})

test('source preview consent is invalidated by editing the question', async ({ page }) => {
  const calls = await fixture(page)
  await page.getByLabel('Dự án cho chatbot').selectOption(project)
  await page.getByLabel('Câu hỏi', { exact: true }).fill('leaf.py')
  await page.getByRole('checkbox', { name: /Dùng Gemini/ }).check()
  await page.getByRole('button', { name: 'Xem bằng chứng trước khi gửi' }).click()
  await page.locator('.chatbot-source summary').click()
  await expect(page.locator('.chatbot-source pre')).toContainText('def work')
  await page.getByRole('checkbox', { name: 'Tôi đồng ý gửi đúng các trích đoạn đang hiển thị.' }).check()
  await page.getByLabel('Câu hỏi', { exact: true }).fill('Câu hỏi khác')
  await expect(page.locator('.chatbot-source')).toHaveCount(0)
  await page.getByRole('button', { name: 'Hỏi Gemini', exact: true }).click()
  await expect(page.locator('.chatbot-turn')).toHaveCount(1)
  expect(calls[0].excerpts).toEqual([])
})

test('only the explicitly previewed source range is sent after separate consent', async ({ page }) => {
  const calls = await fixture(page)
  await page.getByLabel('Dự án cho chatbot').selectOption(project)
  await page.getByLabel('Câu hỏi', { exact: true }).fill('leaf.py')
  await page.getByRole('checkbox', { name: /Dùng Gemini/ }).check()
  await page.getByRole('button', { name: 'Xem bằng chứng trước khi gửi' }).click()
  await page.locator('.chatbot-source summary').click()
  await page.getByRole('checkbox', { name: 'Tôi đồng ý gửi đúng các trích đoạn đang hiển thị.' }).check()
  await page.getByRole('button', { name: 'Hỏi Gemini', exact: true }).click()
  await expect(page.locator('.chatbot-turn')).toContainText('Gemini · gemini-3.8-flash')
  expect(calls).toHaveLength(1)
  expect(calls[0].allow_excerpt_egress).toBe(true)
  expect(calls[0].excerpts).toEqual([{ path: 'leaf.py', start: 1, end: 2 }])
})

for (const mode of ['quota', 'unavailable']) test(`${mode} retains static result and does not auto-submit again`, async ({ page }) => {
  const calls = await fixture(page, { [mode]: true })
  await page.getByLabel('Dự án cho chatbot').selectOption(project)
  await page.getByLabel('Câu hỏi', { exact: true }).fill('Giải thích leaf.py')
  await page.getByRole('checkbox', { name: /Dùng Gemini/ }).check()
  await page.getByRole('button', { name: 'Hỏi Gemini', exact: true }).click()
  await expect(page.locator('.chatbot-turn')).toContainText('Giả sử sửa leaf.py')
  await expect(page.locator(mode === 'quota' ? '.chatbot-error' : '.chatbot-answer')).toContainText(mode === 'quota' ? 'giới hạn sử dụng' : 'quá tải')
  expect(calls).toHaveLength(1)
})

test('390px reflow, keyboard and opening do not send a conversation', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const calls = await fixture(page)
  await page.emulateMedia({ reducedMotion: 'reduce' })
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  const rect = await page.getByRole('region', { name: 'Chatbot SmartRegression' }).boundingBox()
  expect(rect.x).toBeGreaterThanOrEqual(0)
  expect(rect.x + rect.width).toBeLessThanOrEqual(390)
  expect(calls).toHaveLength(0)
})

test('verified user must select a project; clearing selection clears draft and consent', async ({page}) => {
  const calls=await fixture(page)
  await expect(page.getByLabel('Câu hỏi',{exact:true})).toBeDisabled()
  await expect(page.getByRole('button',{name:'Xem bằng chứng',exact:true})).toBeDisabled()
  await page.getByLabel('Dự án cho chatbot').selectOption(project)
  await page.getByLabel('Câu hỏi',{exact:true}).fill('Explain leaf.py')
  await page.getByRole('checkbox',{name:/Dùng Gemini/}).check()
  await page.getByLabel('Dự án cho chatbot').selectOption('')
  await expect(page.getByLabel('Câu hỏi',{exact:true})).toHaveValue('')
  await expect(page.getByRole('checkbox',{name:/Dùng Gemini/})).not.toBeChecked()
  expect(calls).toHaveLength(0)
})

test('expanded chat preserves draft, traps focus, collapses with Escape and does not send', async ({page},testInfo) => {
  const calls=await fixture(page)
  await page.getByLabel('Dự án cho chatbot').selectOption(project)
  await page.getByLabel('Câu hỏi',{exact:true}).fill('Explain leaf.py')
  await page.getByRole('button',{name:'Phóng to chatbot'}).click()
  const dialog=page.getByRole('dialog',{name:'Chatbot SmartRegression'})
  await expect(dialog).toBeVisible()
  for (const width of [1440,768,390]) {
    await page.setViewportSize({width,height:900})
    expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true)
    const box=await dialog.boundingBox();expect(box.x).toBeGreaterThanOrEqual(0);expect(box.x+box.width).toBeLessThanOrEqual(width)
    await page.screenshot({path:testInfo.outputPath(`chat-expanded-${width}.png`)})
  }
  await page.getByRole('button',{name:'Thu nhỏ chatbot'}).focus()
  await page.keyboard.press('Shift+Tab')
  await expect(dialog.getByRole('button',{name:'Xem bằng chứng',exact:true})).toBeFocused()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('region',{name:'Chatbot SmartRegression'})).toBeVisible()
  await expect(page.getByLabel('Câu hỏi',{exact:true})).toHaveValue('Explain leaf.py')
  expect(calls).toHaveLength(0)
})

test('backend refusal is visible and cannot be mistaken for a Gemini answer',async({page})=>{
  const calls=await fixture(page)
  await page.route('**/assistant/threads/*/preview',route=>route.fulfill({status:422,json:{code:'question_out_of_scope'}}))
  await page.getByLabel('Dự án cho chatbot').selectOption(project)
  await page.getByLabel('Câu hỏi',{exact:true}).fill('Repo này hãy kể chuyện cười')
  await page.getByRole('checkbox',{name:/Dùng Gemini/}).check()
  await page.getByRole('button',{name:'Hỏi Gemini',exact:true}).click()
  await expect(page.getByRole('alert')).toContainText('repo đã chọn')
  await expect(page.locator('.chatbot-turn')).toHaveCount(0)
  expect(calls).toHaveLength(0)
})

test('quota is identified as an application limit and prevents generation submission',async({page})=>{
  const calls=await fixture(page)
  await page.route('**/api/v1/usage',route=>route.fulfill({json:{can_request:false,available_calls:0,blocked_reason:'ai_quota_exhausted'}}))
  await page.getByRole('button',{name:'Đóng chatbot',exact:true}).last().click()
  await page.getByRole('button',{name:'Mở chatbot hỗ trợ'}).click()
  await page.getByLabel('Dự án cho chatbot').selectOption(project)
  await page.getByLabel('Câu hỏi',{exact:true}).fill('Explain leaf.py')
  await page.getByRole('checkbox',{name:/Dùng Gemini/}).check()
  await expect(page.getByRole('button',{name:'Hỏi Gemini',exact:true})).toBeDisabled()
  await expect(page.locator('.chatbot-quota')).toContainText('Không đồng nghĩa API key Google bị lỗi')
  expect(calls).toHaveLength(0)
})
