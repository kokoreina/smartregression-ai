import { useEffect, useState } from 'react'
import type { components } from '../../types/generated'
import { productRequest } from '../auth/authClient'
import { FormNotice } from '../auth/AuthViews'

type Watch = components['schemas']['RepositoryWatch']
type Notification = components['schemas']['ChangeNotification']

export function ProjectTracking({ project, archived }: { project: string; archived: boolean }) {
  const [watch, setWatch] = useState<Watch | null>(null), [notes, setNotes] = useState<Notification[]>([])
  const [paths, setPaths] = useState(''), [automatic, setAutomatic] = useState(false), [branch, setBranch] = useState('')
  const [error, setError] = useState(''), [notice, setNotice] = useState(''), [busy, setBusy] = useState(false)
  const base = `/projects/${project}/assistant`
  useEffect(() => {
    let live = true
    void Promise.all([productRequest<Watch | null>(base+'/watch'), productRequest<Notification[]>(base+'/notifications'), productRequest<components['schemas']['RepositoryOverview']>(`/projects/${project}/repository`)]).then(([w, n, repo]) => {
      if (live) { setWatch(w); setNotes(n); setPaths(w?.paths.join('\n') ?? ''); setAutomatic(w?.automatic ?? false); setBranch(w?.branch ?? repo.default_branch) }
    }).catch(cause => { if (live) setError(cause instanceof Error ? cause.message : 'Chưa mở được thông tin theo dõi.') })
    return () => { live = false }
  }, [base, project])
  async function save() {
    setBusy(true); setError(''); setNotice('')
    try {
      const value = await productRequest<Watch>(base+'/watch', 'PUT', { branch, paths: paths.split('\n').map(p => p.trim()).filter(Boolean), automatic, interval_seconds: 600, version: watch?.version ?? 0 })
      setWatch(value); setNotice('Đã lưu lựa chọn theo dõi thay đổi.')
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Chưa lưu được lựa chọn.') }
    finally { setBusy(false) }
  }
  async function check() {
    setBusy(true); setError(''); setNotice('')
    try {
      let value = await productRequest<Watch>(base+'/check', 'POST', {})
      for (let i=0; i<40 && value.pending; i++) { await new Promise(r => setTimeout(r, 1500)); value = await productRequest<Watch>(base+'/watch') }
      setWatch(value); setNotes(await productRequest<Notification[]>(base+'/notifications'))
      setNotice(value.pending ? 'Vẫn đang kiểm tra. Bạn có thể quay lại sau.' : 'Đã kiểm tra thay đổi của phần mã đang theo dõi.')
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Chưa kiểm tra được thay đổi.') }
    finally { setBusy(false) }
  }
  async function markRead(id: string) {
    try { await productRequest(`${base}/notifications/${id}/read`, 'POST', {}); setNotes(await productRequest<Notification[]>(base+'/notifications')) }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Chưa lưu được trạng thái đã đọc.') }
  }
  return <section className="auth-card"><h3>Theo dõi các file cụ thể</h3><p>Nhận thông tin khi phần mã bạn quan tâm thay đổi. Đây là công cụ nâng cao, độc lập với câu hỏi trong trợ lý.</p>{error && <FormNotice error>{error}</FormNotice>}{notice && <FormNotice>{notice}</FormNotice>}
    <label htmlFor="tracking-paths">Đường dẫn cần theo dõi, mỗi dòng một mục</label><textarea id="tracking-paths" value={paths} onChange={e => setPaths(e.target.value)} disabled={busy || archived} />
    <label><input type="checkbox" checked={automatic} onChange={e => setAutomatic(e.target.checked)} disabled={busy || archived} />Tự kiểm tra thay đổi định kỳ</label><button type="button" disabled={busy || archived || !branch} onClick={() => void save()}>Lưu theo dõi</button>
    {watch && <button type="button" disabled={busy || archived} onClick={() => void check()}>Kiểm tra phần đang theo dõi</button>}
    <details><summary>Thay đổi đã phát hiện ({notes.length}) · {notes.filter(n => !n.read_at).length} chưa đọc</summary>{notes.map(n => <article className="tracking-notification" key={n.id}><p>{new Date(n.created_at).toLocaleString('vi-VN')} · {n.report.changes.length} file thay đổi</p><ul>{n.report.changes.map((c, i) => <li key={i}>{c.path} · {({ added: 'Đã thêm', modified: 'Đã sửa', deleted: 'Đã xóa', renamed: 'Đã đổi tên' })[c.change]}</li>)}</ul><details><summary>Những file có thể cần kiểm tra lại</summary><p>Chưa tìm thấy liên hệ không có nghĩa là chắc chắn không bị ảnh hưởng.</p>{n.report.scope_impacts.map(item => <p key={item.path}>{item.path} · {item.relationship === 'direct' ? 'Liên quan trực tiếp' : item.relationship === 'indirect' ? 'Liên quan qua nhiều bước' : 'Đã thay đổi'}<br/>{item.chain.join(' → ')}</p>)}</details>{!n.read_at && <button type="button" onClick={() => void markRead(n.id)}>Đánh dấu đã đọc</button>}<details><summary>Thông tin phiên bản</summary><code>{n.report.base} → {n.report.target}</code></details></article>)}</details>
  </section>
}
