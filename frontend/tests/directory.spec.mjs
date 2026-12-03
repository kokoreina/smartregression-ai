import { test, expect } from '@playwright/test'
const id='11111111-1111-4111-8111-111111111111',sha='a'.repeat(40)
async function fixture(page){
 const calls=[]
 await page.route('**/api/v1/**',async route=>{
  const req=route.request(),u=new URL(req.url()),p=u.pathname.replace('/api/v1',''),send=(json,status=200)=>route.fulfill({json,status})
  if(p==='/capabilities')return send({local_demo:false})
  if(p==='/auth/me')return send({id,display_name:'Synthetic directory user',email:'test@example.com',verified:true})
  if(p==='/auth/csrf')return send({token:'synthetic-csrf'})
  if(p.endsWith('/directory')){
   calls.push(u.searchParams.toString());const folder=u.searchParams.get('path')??'',search=u.searchParams.get('search'),hidden=u.searchParams.get('hidden')==='true',offset=Number(u.searchParams.get('cursor')??0)
   const all=search?[{path:'.agents/config.md',name:'config.md',kind:'file',files_inside:null}]:folder?[{path:'src/main.ts',name:'main.ts',kind:'file',files_inside:null}]:[{path:'src',name:'src',kind:'directory',files_inside:200},...Array.from({length:200},(_,i)=>({path:`file${i}.js`,name:`file${i}.js`,kind:'file',files_inside:null})),...(hidden?[{path:'.agents',name:'.agents',kind:'directory',files_inside:1}]:[])]
   return send({commit:sha,path:folder,entries:all.slice(offset,offset+48),total:all.length,hidden_count:folder?0:1,next_cursor:offset+48<all.length?String(offset+48):null,complete:true})
  }
  if(p.endsWith('/source'))return send({commit:sha,path:u.searchParams.get('path'),line_start:1,line_end:2,content:'export const value = 1'})
  if(p.endsWith('/repository-sync'))return send({repository:{repository_url:'https://github.com/example/repo',full_name:'example/repo',default_branch:'main',commits:[{sha,message:'Dữ liệu kiểm thử',date:'2026-12-01',parents:[]}]},cache_status:'fresh',automatic:false,paused:false,prepared_commit:sha,check:null,last_success_at:'2026-12-01T00:00:00Z',read_job:null})
  return send({code:'fixture_not_found'},404)
 })
 await page.goto(`/app/projects/${id}/explorer?mode=structure&commit=${sha}`)
 await page.getByRole('heading',{name:'Thư mục và file',exact:true}).waitFor();await page.locator('.directory-card').first().waitFor()
 return calls
}
test('cards show one directory, paginate more than 150 entries, and open folders',async({page})=>{
 const calls=await fixture(page);await expect(page.locator('.directory-card')).toHaveCount(48)
 await page.getByRole('button',{name:'Trang sau',exact:true}).click();await expect.poll(()=>calls.at(-1)).toContain('cursor=48')
 await page.getByRole('button',{name:'Trang trước',exact:true}).click();await page.locator('.directory-card').filter({hasText:'src'}).click()
 await expect(page.locator('.directory-card')).toHaveCount(1);await expect(page.locator('.directory-breadcrumb')).toContainText('src')
 await page.locator('.directory-card').click();await expect(page.locator('.directory-file')).toContainText('export const value = 1')
 await page.reload();await expect(page.locator('.directory-file')).toContainText('export const value = 1')
 await page.getByRole('button',{name:'Đóng file',exact:true}).click();await expect(page).not.toHaveURL(/path=/)
 await expect(page.locator('.react-flow')).toHaveCount(0)
})
test('hidden items remain searchable and can be revealed',async({page})=>{
 await fixture(page);await page.getByRole('button',{name:/Mở tệp cấu hình/}).click();await page.getByLabel('Tìm trong dự án',{exact:true}).fill('config')
 await page.getByRole('button',{name:'Tìm',exact:true}).click();await expect(page.locator('.directory-card')).toContainText('.agents/config.md')
 await page.getByRole('button',{name:'Mở thư mục chứa'}).click();await expect(page.locator('.directory-breadcrumb')).toContainText('.agents')
})
test('explicit file link opens source and view choice survives reload',async({page})=>{
 await fixture(page);await page.getByLabel('Kiểu xem').selectOption('list');await page.reload();await expect(page.getByLabel('Kiểu xem')).toHaveValue('list')
 await page.goto(`/app/projects/${id}/explorer?mode=structure&commit=${sha}&scope=src&path=src%2Fmain.ts&directory_view=cards`)
 await expect(page.getByLabel('Kiểu xem')).toHaveValue('cards');await expect(page.locator('.directory-file')).toContainText('export const value = 1')
})

test('search and page position survive a reload',async({page})=>{
 await fixture(page);await page.getByRole('button',{name:'Trang sau',exact:true}).click()
 await expect(page).toHaveURL(/directory_offset=48/);await page.reload()
 await expect(page.locator('.directory-pages')).toContainText('Trang 2')
 await page.getByLabel('Tìm trong dự án',{exact:true}).fill('config');await page.getByRole('button',{name:'Tìm',exact:true}).click()
 await expect(page).toHaveURL(/directory_search=config/);await page.reload()
 await expect(page.getByLabel('Tìm trong dự án',{exact:true})).toHaveValue('config')
 await expect(page.locator('.directory-card')).toContainText('.agents/config.md')
})
for(const theme of ['light','dark'])test(`directory remains readable by keyboard on narrow screens: ${theme}`,async({page})=>{
 await page.addInitScript(t=>localStorage.setItem('smartregression.theme',t),theme);await fixture(page)
 for(const width of [1440,768,390]){await page.setViewportSize({width,height:1000});expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1)).toBe(true)}
 await page.locator('.directory-card').first().focus();await expect(page.locator('.directory-card').first()).toBeFocused();await page.keyboard.press('Enter');await expect(page.locator('.directory-breadcrumb')).toContainText('src')
})
