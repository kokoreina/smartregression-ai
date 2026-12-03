import { useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import type { components } from '../../../types/generated'
import { productRequest } from '../../auth/authClient'
import { FormNotice } from '../../auth/AuthViews'
import { DiagramModeView } from './DiagramWorkspace'
import './directory.css'

type Page = components['schemas']['DirectoryPage']
type Source = components['schemas']['SourceRange']
const failure = (cause: unknown) => cause instanceof Error ? cause.message : 'Chưa mở được thư mục. Hãy thử lại.'

export function DirectoryBrowser({ project, commit }: { project: string; commit: string }) {
  const [params, setParams] = useSearchParams(), path = params.get('scope') ?? ''
  const [page, setPage] = useState<{ key: string; value: Page } | null>(null)
  const cursor = Math.max(0, Number(params.get('directory_offset') ?? 0) || 0), search = params.get('directory_search') ?? ''
  function listing(value: string, offset = 0) {
    setParams(old => { const next = new URLSearchParams(old); if (value) next.set('directory_search', value); else next.delete('directory_search'); if (offset) next.set('directory_offset', String(offset)); else next.delete('directory_offset'); return next }, { replace: true })
  }
  const [query, setQuery] = useState(params.get('directory_search') ?? '')
  const [hidden, setHidden] = useState(false), [view, setView] = useState<'cards'|'list'|'diagram'>(() => { let remembered: string | null = null; try { remembered = localStorage.getItem(`directory-view:${project}:${commit}`) } catch { /* URL and current-tab state still work. */ } const saved = params.get('directory_view') ?? remembered; return saved === 'list' || saved === 'diagram' ? saved : 'cards' })
  const [error, setError] = useState(''), [busy, setBusy] = useState(false), [treeOpen, setTreeOpen] = useState(false)
  const [source, setSource] = useState<Source | null>(null), [fileError, setFileError] = useState('')
  const file = params.get('path') ?? ''
  const request = useRef(0)
  const queryKey = `${project}:${commit}:${path}:${cursor}:${search}:${hidden}`
  useEffect(() => {
    if (view === 'diagram') return
    let live = true
    const loading = window.setTimeout(() => { if (live) { setBusy(true); setError('') } }, 0)
    const values = new URLSearchParams({ path, cursor: String(cursor), search, hidden: String(hidden) })
    void productRequest<Page>(`/projects/${project}/diagrams/${commit}/directory?${values}`).then(value => { if (live) setPage({ key: queryKey, value }) }).catch(cause => { if (live) setError(failure(cause)) }).finally(() => { if (live) setBusy(false) })
    return () => { live = false; window.clearTimeout(loading) }
  }, [project, commit, path, cursor, search, hidden, view, queryKey])
  useEffect(() => {
    if (!file) return
    let live = true
    const epoch = ++request.current
    void productRequest<Source>(`/projects/${project}/architecture/system/source?${new URLSearchParams({ commit, path: file, start: '1', end: '100' })}`).then(value => { if (live && request.current === epoch) { setSource(value); setFileError('') } }).catch(() => { if (live && request.current === epoch) setFileError('Chưa có nội dung file này trong dữ liệu đã đọc.') })
    return () => { live = false }
  }, [project, commit, file])
  function chooseView(value: 'cards'|'list'|'diagram') {
    setView(value); try { localStorage.setItem(`directory-view:${project}:${commit}`, value) } catch { /* Keep the choice in the URL. */ }
    setParams(old => { const next = new URLSearchParams(old); next.set('directory_view', value); return next }, { replace: true })
  }
  function open(folder: string) {
    setQuery(''); setSource(null); setHidden(false); setTreeOpen(false); request.current += 1
    setParams(old => { const next = new URLSearchParams(old); if (folder) next.set('scope', folder); else next.delete('scope'); next.delete('path'); next.delete('directory_offset'); next.delete('directory_search'); return next })
  }
  function read(name: string, kind: string) {
    if (kind === 'symlink' || kind === 'submodule') { setError('Đây là liên kết. Ứng dụng chỉ hiển thị vị trí và không mở đích liên kết.'); return }
    if (name === file) return
    setSource(null); setFileError(''); request.current += 1
    setParams(old => { const next = new URLSearchParams(old); next.set('path', name); return next }, { replace: true })
  }
  if (view === 'diagram') return <><button type="button" onClick={() => chooseView('cards')}>← Quay lại thư mục</button><DiagramModeView project={project} commit={commit} mode="structure" /></>
  const current = page?.key === queryKey ? page.value : null, crumbs = path ? path.split('/') : []
  return <section className="directory-browser" aria-label="Cấu trúc dự án" aria-busy={busy}>
    <div className="directory-toolbar"><h2>Thư mục và file</h2><div><button className="directory-tree-toggle" type="button" aria-expanded={treeOpen} onClick={() => setTreeOpen(v => !v)}>Thư mục</button><label>Kiểu xem<select value={view} onChange={e => chooseView(e.target.value as typeof view)}><option value="cards">Thẻ</option><option value="list">Danh sách</option><option value="diagram">Sơ đồ nhánh</option></select></label></div></div>
    <nav className="directory-breadcrumb" aria-label="Đường dẫn thư mục"><button onClick={() => open('')}>Dự án</button>{crumbs.map((part, i) => <span key={i}> / <button onClick={() => open(crumbs.slice(0, i + 1).join('/'))}>{part}</button></span>)}</nav>
    <form className="directory-search" onSubmit={e => { e.preventDefault(); listing(query.trim()) }}><label htmlFor="directory-search">Tìm trong dự án</label><input id="directory-search" value={query} onChange={e => setQuery(e.target.value)} placeholder="Tên file hoặc thư mục…" maxLength={120} /><button>Tìm</button>{search && <button type="button" onClick={() => { setQuery(''); listing('') }}>Xóa tìm kiếm</button>}</form>
    {error && <FormNotice error>{error}</FormNotice>}
    <div className={`directory-layout${treeOpen ? ' tree-visible' : ''}`}>
      <aside className="directory-tree" aria-label="Điều hướng thư mục"><strong>Thư mục đang xem</strong><button onClick={() => open('')}>Dự án</button>{crumbs.map((part, i) => <button key={i} onClick={() => open(crumbs.slice(0, i + 1).join('/'))}>{'› '.repeat(i + 1)}{part}</button>)}{current?.entries.filter(e => e.kind === 'directory').map(e => <button key={e.path} onClick={() => open(e.path)}>▸ {e.name}</button>)}</aside>
      <div className="directory-items"><div className="directory-result-heading"><span>{busy ? 'Đang mở thư mục…' : current ? `${current.total} mục${search ? ' phù hợp' : ' trong thư mục này'}` : ''}</span>{!!current?.hidden_count && !search && <button type="button" aria-pressed={hidden} onClick={() => { setHidden(v => !v); listing(search) }}>{hidden ? 'Thu gọn' : 'Mở'} tệp cấu hình và thư mục ẩn ({current.hidden_count})</button>}</div>
        {current && !current.complete && <p className="directory-warning">Danh sách chưa đầy đủ vì một số phần của dự án chưa được đọc.</p>}
        <ul className={`directory-grid is-${view}`}>{current?.entries.map(e => <li key={e.path}><button className="directory-card" type="button" onClick={() => e.kind === 'directory' ? open(e.path) : void read(e.path, e.kind)}><span className={`directory-icon ${e.kind}`} aria-hidden="true">{e.kind === 'directory' ? '▰' : '▤'}</span><span><strong>{e.name}</strong><small>{search ? e.path : e.kind === 'directory' ? e.files_inside === null ? 'Mở thư mục' : `${e.files_inside} file bên trong` : e.kind === 'symlink' ? 'Liên kết' : e.kind === 'submodule' ? 'Dự án liên kết' : 'Mở file'}</small></span></button>{search && <button className="directory-parent" type="button" onClick={() => open(e.path.includes('/') ? e.path.slice(0, e.path.lastIndexOf('/')) : '')}>Mở thư mục chứa</button>}</li>)}</ul>
        {!busy && current?.total === 0 && <p>{search ? 'Không tìm thấy mục phù hợp. Thử tên ngắn hơn hoặc quay lại thư mục gốc.' : 'Thư mục này chưa có mục nào để hiển thị.'}</p>}
        <div className="directory-pages"><button type="button" disabled={busy || cursor === 0} onClick={() => listing(search, Math.max(0, cursor - 48))}>Trang trước</button><span>Trang {Math.floor(cursor / 48) + 1}</span><button type="button" disabled={busy || !current?.next_cursor} onClick={() => listing(search, Number(current?.next_cursor))}>Trang sau</button></div>
      </div>
      {file && <aside className="directory-file" aria-label="Nội dung file"><button type="button" onClick={() => { setParams(old => { const next = new URLSearchParams(old); next.delete('path'); return next }, { replace: true }); request.current += 1 }}>Đóng file</button><h3>{file}</h3>{fileError ? <p>{fileError}</p> : source?.path === file ? <><p>Đang xem dòng {source.line_start}–{source.line_end}.</p><pre tabIndex={0}><code>{source.content}</code></pre></> : <p role="status">Đang mở file…</p>}</aside>}
    </div>
  </section>
}
