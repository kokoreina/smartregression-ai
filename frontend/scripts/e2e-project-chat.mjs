// Actual FastAPI/PostgreSQL/SMTP/native Archify. Explicit synthetic source/provider.
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from '@playwright/test'

const origin = 'http://127.0.0.1:8150'
const output = fileURLToPath(new URL('../../var/ux-chat-v2/browser/', import.meta.url))
await fs.mkdir(output, { recursive: true })
const browser = await chromium.launch({ executablePath: process.env.SMARTREGRESSION_TEST_CHROMIUM, headless: true })
const results = [], errors = [], consoleErrors = [], httpErrors = []
const password = 'Synthetic chat password 2026!'
const commit = 'b'.repeat(40)
async function api(context, endpoint, data, csrf = true) {
  const token = (await (await context.request.get(origin+'/api/v1/auth/csrf')).json()).token
  return context.request.post(origin+endpoint, { headers:{ Origin:origin, ...(csrf?{'X-CSRF-Token':token}:{}) }, data })
}
async function account(index) {
  const context = await browser.newContext({ viewport:{ width:1440,height:1100 }, acceptDownloads:true })
  const page = await context.newPage(), email=`chat_${Date.now()}_${index}@example.com`
  page.on('pageerror', e=>errors.push(e.message))
  page.on('console', e=>{if(e.type()==='error')consoleErrors.push(e.text())})
  page.on('response', async r=>{if(r.status()>=400){let code='';try{code=String((await r.json()).code ?? '')}catch{/* non-JSON response */}httpErrors.push({status:r.status(),path:new URL(r.url()).pathname,code})}})
  await page.goto(origin+'/register')
  await page.getByLabel('Tên hiển thị',{exact:true}).fill('Synthetic chat '+index)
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
 for(let index=1;index<=2;index++){
  const current=await account(index);accounts.push(current)
  const {context,page,email}=current
  let created=await api(context,'/api/v1/projects',{title:`Synthetic chat rehearsal ${index}`,repository_url:'https://github.com/owner/repo'})
  for(let i=0;i<10 && created.status()===422 && (await created.json()).code==='repository_metadata_pending';i++){await new Promise(r=>setTimeout(r,300));created=await api(context,'/api/v1/projects',{title:`Synthetic chat rehearsal ${index}`,repository_url:'https://github.com/owner/repo'})}
  assert.equal(created.status(),201,await created.text()); const project=(await created.json()).id
  current.base=`/api/v1/projects/${project}/assistant/v2`;current.project=project
  await context.request.post(origin+`/__test__/grant?email=${email}`,{headers:{'X-Test-Inbox':'synthetic-e2e-only'}})
  await page.goto(origin+'/reports');await page.getByRole('button',{name:/Hỏi trợ lý/}).click()
  await page.getByLabel('Dự án',{exact:true}).selectOption(project)
  const question='Nếu thêm thanh toán để mở khóa tài khoản VIP và chỉ VIP mới được chơi trò chơi thì dự án thay đổi thế nào?'
  await page.getByLabel('Câu hỏi về dự án').fill(question)
  await page.getByRole('button',{name:'Gửi',exact:true}).click()
  const permission=page.getByRole('dialog',{name:'Cho phép trợ lý đọc dữ liệu dự án?'})
  await permission.waitFor({timeout:120000})
  assert.equal((await (await context.request.get(origin+'/api/v1/usage')).json()).used_calls,0)
  await permission.getByLabel(/Tôi đồng ý/).check();await permission.getByRole('button',{name:'Đồng ý',exact:true}).click()
  await page.getByRole('button',{name:'Gửi',exact:true}).click()
  await page.locator('.chat-answer').first().waitFor({timeout:90000})
  assert((await page.locator('.chat-answer').first().innerText()).includes('quyền chơi'))
  await page.getByLabel('Câu hỏi về dự án').fill('Phần đó cần kiểm tra gì?');await page.getByRole('button',{name:'Gửi',exact:true}).click()
  await page.locator('.chat-answer').nth(1).waitFor({timeout:90000})
  assert.equal((await (await context.request.get(origin+'/api/v1/usage')).json()).used_calls,2)
  const savedThreads=await (await context.request.get(origin+current.base+'/threads')).json()
  assert.equal(savedThreads.length,1);current.thread=savedThreads[0].id
  await page.locator('.chat-answer').first().getByText('Xem file và nguồn tham khảo',{exact:true}).click()
  await page.locator('.chat-answer').first().getByRole('link').first().click()
  await page.getByRole('heading',{name:'Thư mục và file',exact:true}).waitFor()
  assert.equal(await page.locator('.chat-answer').count(),2)
  await page.locator('.directory-card').first().waitFor({timeout:30000})
  assert((await page.locator('.directory-card').count())>0)
  await page.screenshot({path:path.join(output,`split-${index}.png`),fullPage:true})
  await page.getByRole('button',{name:'Đóng trợ lý',exact:true}).click()
  const directory=await (await context.request.get(origin+`/api/v1/projects/${project}/diagrams/${commit}/directory`)).json()
  assert(directory.entries.length<=48 && directory.total>0)
  await page.screenshot({path:path.join(output,`directory-${index}.png`),fullPage:true})
  await page.getByRole('button',{name:/Hỏi trợ lý/}).click()
  await page.getByRole('button',{name:'Mở toàn màn hình'}).click()
  assert(await page.locator('.workspace-shell').evaluate(e=>e.inert))
  await page.getByRole('button',{name:'Đóng trợ lý',exact:true}).focus();await page.keyboard.press('Escape')
  await page.getByRole('button',{name:/Hỏi trợ lý/}).waitFor()
  await page.getByRole('button',{name:/Hỏi trợ lý/}).click()
  await page.getByLabel('Câu hỏi về dự án').fill('Giải thích lỗi kết nối trong dự án')
  await page.getByRole('button',{name:'Gửi',exact:true}).click()
  await page.getByRole('alert').filter({hasText:'Dịch vụ đang bận'}).waitFor({timeout:30000})
  assert.equal(await page.getByLabel('Câu hỏi về dự án').inputValue(),'Giải thích lỗi kết nối trong dự án')
  await page.reload();await page.getByRole('button',{name:/Hỏi trợ lý/}).click();await page.getByLabel('Dự án',{exact:true}).selectOption(project)
  await page.locator('.chat-menu summary').click();await page.locator('.chat-menu').getByRole('button',{name:'Lịch sử',exact:true}).click()
  await page.locator('.chat-history-item').first().click();await page.locator('.chat-answer').first().waitFor()
  assert.equal((await (await context.request.get(origin+'/api/v1/usage')).json()).used_calls,3)
  if(index===1){
   for(const theme of ['light','dark'])for(const width of [1440,768,390]){
    await page.evaluate(theme=>{localStorage.setItem('smartregression.theme',theme);document.documentElement.dataset.theme=theme},theme)
    await page.setViewportSize({width,height:1000});assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
    await page.screenshot({path:path.join(output,`chat-${theme}-${width}.png`),fullPage:true})
   }
   await page.setViewportSize({width:1440,height:1000});await page.emulateMedia({reducedMotion:'reduce'})
   const zoom = await context.newCDPSession(page)
   await zoom.send('Emulation.setDeviceMetricsOverride',{width:720,height:500,deviceScaleFactor:2,mobile:false})
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
   await page.screenshot({path:path.join(output,'chat-zoom-200.png'),fullPage:true})
  }
  results.push(`Rehearsal ${index}: real signup/SMTP/session, reader prepare, consent, two answers, directory/split, fullscreen, provider failure, history/reload without generation`)
 }
 for(const other of [accounts[1]]){
  const ctx=other.context,first=accounts[0]
  for(const endpoint of ['/context','/threads',`/threads/${first.thread}/messages`])assert.equal((await ctx.request.get(origin+first.base+endpoint)).status(),404)
 }
 assert.deepEqual(errors,[])
 const unexpected=httpErrors.filter(e=>!(e.status===401 && e.path==='/api/v1/auth/me'))
 assert.deepEqual(unexpected,[])
 const unexpectedConsole=consoleErrors.filter(value=>!value.includes('Failed to load resource: the server responded with a status of 401'))
 assert.deepEqual(unexpectedConsole,[])
 results.push('Independent verified owners denied cross-project chat context, threads and messages; no unexpected page/HTTP errors')
 await fs.writeFile(path.join(output,'result.json'),JSON.stringify({passed:true,results,page_errors:errors,console_errors:consoleErrors,http_errors:httpErrors,scope:'Real PostgreSQL/API/SMTP/browser; synthetic GitHub/provider only'},null,2))
 console.log(JSON.stringify({passed:true,checks:results.length,evidence:output}))
}catch(error){await fs.writeFile(path.join(output,'failure.json'),JSON.stringify({passed:false,error:String(error),results,page_errors:errors,console_errors:consoleErrors,http_errors:httpErrors},null,2));throw error}
finally{await browser.close()}
