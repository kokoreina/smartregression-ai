// Actual FastAPI/PostgreSQL/SMTP/native Archify. Explicit synthetic source/provider.
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from '@playwright/test'

const origin = 'http://127.0.0.1:8150'
const output = fileURLToPath(new URL('../../var/architecture-v2/browser/', import.meta.url))
await fs.mkdir(output, { recursive: true })
const browser = await chromium.launch({ executablePath: process.env.SMARTREGRESSION_TEST_CHROMIUM, headless: true })
const results = [], errors = [], consoleErrors = [], httpErrors = []
const password = 'Synthetic architecture password 2026!'
const commit = 'b'.repeat(40)
async function api(context, endpoint, data, csrf = true) {
  const token = (await (await context.request.get(origin+'/api/v1/auth/csrf')).json()).token
  return context.request.post(origin+endpoint, { headers:{ Origin:origin, ...(csrf?{'X-CSRF-Token':token}:{}) }, data })
}
async function account(index) {
  const context = await browser.newContext({ viewport:{ width:1440,height:1100 }, acceptDownloads:true })
  const page = await context.newPage(), email=`system_${Date.now()}_${index}@example.com`
  page.on('pageerror', e=>errors.push(e.message))
  page.on('console', e=>{if(e.type()==='error')consoleErrors.push(e.text())})
  page.on('response', async r=>{if(r.status()>=400){let code='';try{code=String((await r.json()).code ?? '')}catch{/* non-JSON response */}httpErrors.push({status:r.status(),path:new URL(r.url()).pathname,code})}})
  await page.goto(origin+'/register')
  await page.getByLabel('Tên hiển thị',{exact:true}).fill('Synthetic architecture '+index)
  await page.getByLabel('Email',{exact:true}).fill(email)
  await page.getByLabel('Mật khẩu',{exact:true}).fill(password)
  await page.getByLabel('Nhập lại mật khẩu',{exact:true}).fill(password)
  await page.getByRole('button',{name:'Tạo tài khoản',exact:true}).click()
  await page.waitForURL('**/check-email')
  const inbox=await context.request.get(origin+`/__test__/mail?email=${email}`,{headers:{'X-Test-Inbox':'synthetic-e2e-only'}})
  const link=(await inbox.json()).messages.findLast(m=>m.body.includes('/verify-email#token=')).body.trim()
  await page.goto(link)
  await page.getByRole('button',{name:'Xác nhận email',exact:true}).click()
  await page.getByText('Email đã được xác thực.',{exact:false}).waitFor()
  await page.goto(origin+'/login')
  await page.getByLabel('Email',{exact:true}).fill(email)
  await page.getByLabel('Mật khẩu',{exact:true}).fill(password)
  await page.getByRole('button',{name:'Đăng nhập',exact:true}).click()
  await page.waitForURL('**/app')
  return {context,page,email}
}
try {
  const accounts=[]
  for(let index=1;index<=2;index++) {
    const current=await account(index);accounts.push(current)
    const {context,page,email}=current
    let created=await api(context,'/api/v1/projects',{title:`Synthetic system rehearsal ${index}`,repository_url:'https://github.com/owner/repo'})
    for(let attempt=0;attempt<10 && created.status()===422 && (await created.json()).code==='repository_metadata_pending';attempt++){await new Promise(resolve=>setTimeout(resolve,300));created=await api(context,'/api/v1/projects',{title:`Synthetic system rehearsal ${index}`,repository_url:'https://github.com/owner/repo'})}
    assert.equal(created.status(),201,await created.text())
    const project=(await created.json()).id
    const base=`/api/v1/projects/${project}/architecture/system`
    current.base=base
    assert.equal((await api(context,base+'/jobs',{commit,idempotency_key:'csrf-rejected-key'},false)).status(),403)
    await page.goto(origin+`/app/projects/${project}/explorer?mode=architecture`)
    await page.getByRole('heading',{name:'Kiến trúc tổng thể dự án',exact:true}).waitFor()
    const frame=page.frameLocator('iframe[title="Sơ đồ kiến trúc Archify"]')
    await frame.locator('svg [data-node-id]').first().waitFor({timeout:90000})
    const saved=await (await context.request.get(origin+base)).json()
    assert.equal(saved.document.commit,commit)
    assert.equal(saved.document.origin,'static')
    assert.deepEqual(new Set(saved.document.components.filter(c=>c.environment==='application').map(c=>c.category)),new Set(['frontend','backend','database','security','infrastructure']))
    assert(saved.document.relationships.some(e=>e.kind==='request'))
    results.push(`Rehearsal ${index}: signup, SMTP confirmation, session, automatic static job, real native diagram`)

    const noConsent=await api(context,base+'/generations',{commit,context_hash:'a'.repeat(64),idempotency_key:'no-consent-generation'})
    assert.equal(noConsent.status(),422)
    assert.equal((await noConsent.json()).code,'metadata_egress_consent_required')
    const native=await (await context.request.get(origin+base+`/render?commit=${commit}`)).json()
    assert(native.html.includes("connect-src 'none'"))
    assert.equal(await page.locator('iframe[title="Sơ đồ kiến trúc Archify"]').getAttribute('sandbox'),'allow-scripts allow-downloads allow-modals')
    await page.evaluate(()=>window.postMessage({type:'architecture-node',nonce:'spoof',id:'spoof'},'*'))
    assert.equal(await page.locator('.system-inspector').count(),0)
    await page.locator('.system-accessible summary').click()
    await page.locator('.system-accessible li button').first().click()
    await page.getByRole('button',{name:'Mở bằng chứng trong nguồn',exact:true}).first().click()
    await page.locator('.system-inspector pre').waitFor()
    assert((await page.locator('.system-inspector pre').innerText()).length>0)
    await page.getByRole('button',{name:'Đóng chi tiết',exact:true}).click()
    await page.getByLabel('Góc nhìn',{exact:true}).selectOption('production')
    await frame.locator('svg [data-node-id]').first().waitFor({timeout:60000})
    assert.equal(new URL(page.url()).searchParams.get('architecture_view'),'production')
    await page.getByLabel('Góc nhìn',{exact:true}).selectOption('overview')
    await frame.locator('svg [data-node-id]').first().waitFor({timeout:60000})
    await page.getByRole('button',{name:'Phóng to kiến trúc',exact:true}).click()
    await page.locator('dialog.system-fullscreen[open]').waitFor()
    await page.getByRole('button',{name:'Thu gọn kiến trúc',exact:true}).focus()
    await page.keyboard.press('Escape')
    await page.locator('dialog.system-fullscreen[open]').waitFor({state:'hidden'})
    assert(await page.getByRole('button',{name:'Phóng to kiến trúc',exact:true}).evaluate(e=>document.activeElement===e))

    const jsonDownload=page.waitForEvent('download')
    await page.getByRole('button',{name:'Xuất JSON kiến trúc',exact:true}).click()
    await (await jsonDownload).saveAs(path.join(output,`rehearsal-${index}.json`))
    const exported=JSON.parse(await fs.readFile(path.join(output,`rehearsal-${index}.json`),'utf8'))
    assert.equal(exported.document.artifact_kind,'system_architecture')
    assert.equal(exported.document.commit,commit)
    await page.reload()
    await frame.locator('svg [data-node-id]').first().waitFor({timeout:60000})
    results.push(`Rehearsal ${index}: CSRF/consent, nonce spoof, environment views, keyboard evidence, fullscreen focus, JSON provenance, reload`)

    const inventory=await (await context.request.get(origin+base+`/inventory?commit=${commit}`)).json()
    assert(inventory.entries.length>0)
    if(index===1){
      await page.locator('.system-scope-browser summary').click()
      const directory=page.locator('.system-scope-browser li').filter({has:page.locator('code',{hasText:/^infra$/})})
      await directory.getByRole('button',{name:'Đọc sâu thư mục này',exact:true}).click()
      await page.waitForURL('**architecture_scope=infra*')
      await frame.locator('svg [data-node-id]').first().waitFor({timeout:90000})
      const scoped=await (await context.request.get(origin+base+`?commit=${commit}&scope=infra`)).json()
      assert.equal(scoped.document.scope,'infra')
      assert(scoped.document.source_paths.every(p=>p.startsWith('infra/')))
      await page.getByRole('button',{name:'Về tổng quan dự án',exact:true}).click()
      await frame.locator('svg [data-node-id]').first().waitFor({timeout:90000})
      results.push('Owned inventory, scoped static read and return to overview without AI')
    }
    // Fake provider is confined to this disposable fixture. Account quota still real.
    await context.request.post(origin+`/__test__/grant?email=${email}`,{headers:{'X-Test-Inbox':'synthetic-e2e-only'}})
    await page.getByRole('button',{name:'Xem dữ liệu và các gói gửi AI',exact:true}).click()
    await page.locator('.system-consent').waitFor()
    const generate=page.getByRole('button',{name:'Tạo kiến trúc hệ thống bằng AI',exact:true})
    assert(await generate.isDisabled())
    await page.getByLabel('Tôi đồng ý gửi thông tin dự án và các bằng chứng đã hiển thị.',{exact:true}).check()
    assert(await generate.isDisabled())
    await page.getByLabel('Tôi đồng ý gửi các trích đoạn và cho Gemini đọc bổ sung trong danh sách file đã hiển thị, theo giới hạn của lần tạo này.',{exact:true}).check()
    await generate.click()
    await page.getByRole('heading',{name:'Kiến trúc AI đã được lưu',exact:true}).waitFor({timeout:90000})
    const before=await (await context.request.get(origin+'/__test__/repository-counts',{headers:{'X-Test-Inbox':'synthetic-e2e-only'}})).json()
    await page.reload()
    await page.getByRole('heading',{name:'Kiến trúc AI đã được lưu',exact:true}).waitFor()
    await frame.locator('svg [data-node-id]').first().waitFor({timeout:60000})
    const after=await (await context.request.get(origin+'/__test__/repository-counts',{headers:{'X-Test-Inbox':'synthetic-e2e-only'}})).json()
    assert.equal(after.web_ai_requests,before.web_ai_requests)
    results.push(`Rehearsal ${index}: exact preview, two consents, quota-backed synthetic generation and replay without AI call`)

    if(index===1) {
      for(const format of ['svg','png']) {
        await frame.locator('#btn-export').click()
        const downloading = page.waitForEvent('download',{timeout:60000})
        await frame.locator(`button[data-format="${format}"]`).click()
        const file = path.join(output,`native-export.${format}`)
        await (await downloading).saveAs(file)
        const bytes = await fs.readFile(file)
        assert(bytes.length>500)
        if(format==='svg')assert(bytes.toString().includes(commit))
      }
      for(const width of [390,768,1440,1920])for(const theme of ['light','dark']) {
        await page.setViewportSize({width,height:1100})
        await page.evaluate(t=>{localStorage.setItem('smartregression-theme',t);document.documentElement.dataset.theme=t},theme)
        await frame.locator('svg [data-node-id]').first().waitFor()
        await page.mouse.move(0,0)
        await page.screenshot({path:path.join(output,`${width}-${theme}.png`),fullPage:true,animations:'disabled'})
        assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),`page overflow ${width} ${theme}`)
      }
      await page.emulateMedia({reducedMotion:'reduce'})
      await page.evaluate(()=>document.documentElement.style.fontSize='200%')
      await page.screenshot({path:path.join(output,'text-200-percent.png'),fullPage:true})
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
      await page.evaluate(()=>document.documentElement.style.fontSize='')
      await page.setViewportSize({width:1440,height:1100})
      await page.waitForFunction(()=>{const image=document.querySelector('.system-print-image');return image?.complete && image.naturalWidth>0})
      await page.emulateMedia({media:'print'})
      await page.pdf({path:path.join(output,'architecture.pdf'),format:'A4',landscape:true,printBackground:true})
      await page.emulateMedia({media:'screen'})
      results.push('Native SVG/PNG downloads; 390/768/1440/1920 light/dark, text 200%, reduced motion and browser PDF')
    }
  }
  const [a,b]=accounts
  for(const suffix of ['',`/inventory?commit=${commit}`,`/render?commit=${commit}`,`/source?commit=${commit}&path=app.js&start=1&end=1`])assert.equal((await b.context.request.get(origin+a.base+suffix)).status(),404)
  assert.equal((await api(b.context,a.base+'/jobs',{commit,idempotency_key:'foreign-owner-job'})).status(),404)
  const guest=await browser.newContext()
  assert([401,403].includes((await guest.request.get(origin+a.base)).status()))
  await guest.close()
  results.push('Independent verified owner denied document/native/source/job; guest denied')
  assert.deepEqual(errors,[])
  assert(httpErrors.every(e=>e.status===401 && e.path==='/api/v1/auth/me'),JSON.stringify(httpErrors))
  await fs.writeFile(path.join(output,'result.json'),JSON.stringify({passed:true,results,page_errors:errors,console_errors:consoleErrors,http_errors:httpErrors,scope:'Real browser/API/DB/SMTP/native renderer; synthetic GitHub/provider, no live Gemini'},null,2))
  console.log(JSON.stringify({passed:true,checks:results.length,evidence:output}))
} catch(error) {
  await fs.writeFile(path.join(output,'result.json'),JSON.stringify({passed:false,results,error:error.message,page_errors:errors,console_errors:consoleErrors},null,2))
  throw error
} finally {await browser.close()}
