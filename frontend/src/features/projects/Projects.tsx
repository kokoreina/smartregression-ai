import { activityLabel } from '../../content/presentation'
import { ProjectTracking } from './ProjectTracking'
import { RepositorySyncProvider, RepositorySyncBanner } from './RepositorySync'
import { useEffect, useRef, useState } from 'react'
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import type { components } from '../../types/generated'
import { AccountError, productRequest } from '../auth/authClient'
import { FormNotice } from '../auth/AuthViews'
import './projects.css'
import { ProjectRuns } from './Runs'
import { ResumeLink } from '../explorer/Notes'
import { Explorer } from '../explorer/Explorer'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { CommitFeed } from './CommitFeed'
import { ProjectMembers } from './ProjectMembers'
import { notifyRefresh } from './notificationEvents'

type Project = components['schemas']['Project']
type Page = components['schemas']['ProjectPage']
type ActivityPage = components['schemas']['ActivityPage']

function errorMessage(error: unknown): string {
  if (error instanceof AccountError) {
    const messages: Record<string, string> = {
      active_project_limit: 'Bạn có tối đa 20 dự án đang hoạt động. Hãy lưu trữ một dự án trước.',
      version_conflict: 'Dự án đã được cập nhật ở nơi khác. Hãy tải lại trước khi sửa.',
      repository_lookup_failed: 'Chưa truy cập được repo GitHub public. Kiểm tra URL, mạng hoặc giới hạn GitHub.',
      project_not_found: 'Dự án không tồn tại hoặc bạn không có quyền truy cập.',
      project_storage_unavailable: 'Dịch vụ dự án chưa sẵn sàng. Vui lòng thử lại sau.',
      repository_locked: 'Dự án đã có dữ liệu gắn với repo hiện tại. Hãy tạo dự án mới để giữ đúng lịch sử và bằng chứng.',
      project_busy: 'Dự án còn phân tích, AI hoặc đồng bộ đang chạy. Hãy đợi hoàn tất rồi xóa.',
      project_not_deleted: 'Dự án không còn trong Thùng rác. Hãy tải lại danh sách.',
      microservice_architecture_required: 'Hệ thống chỉ tiếp nhận repository theo kiến trúc Microservices / đa dịch vụ (cần có nhiều service độc lập, nhiều Dockerfile, Docker Compose hoặc Kubernetes/Helm).',
    }
    const message = messages[error.code]
    if (message) return message
  }
  return error instanceof Error ? error.message : 'Không thể hoàn tất yêu cầu.'
}

export function Projects({ mode = 'projects' }: { mode?: 'projects' | 'trash' }) {
  const navigate = useNavigate()
  const location = useLocation()
  const [items, setItems] = useState<Project[]>([])
  const [cursor, setCursor] = useState<string | null>(null)
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const deleted = mode === 'trash'
  const [notice, setNotice] = useState<string>(location.state?.notice ?? '')
  const [deleting, setDeleting] = useState<Project | null>(null)
  const [purging, setPurging] = useState<Project | null>(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [title, setTitle] = useState('')
  const [url, setUrl] = useState('')
  const [showCreate, setShowCreate] = useState(() => new URLSearchParams(location.search).get('create') === '1')
  const [refresh, setRefresh] = useState(0)
  const flight = useRef(false)
  const sequence = useRef(0)

  useEffect(() => {
    const trimmed = search.trim()
    if (trimmed === query) return
    const timer = window.setTimeout(() => {
      setError('')
      setCursor(null)
      setQuery(trimmed)
    }, 180)
    return () => window.clearTimeout(timer)
  }, [search, query])

  useEffect(() => {
    const generation = ++sequence.current
    let cancelled = false
    productRequest<Page>(`/projects?search=${encodeURIComponent(query)}&archived=false&deleted=${deleted}`)
      .then(page => { if (!cancelled && generation === sequence.current) { setItems(page.items); setCursor(page.next_cursor ?? null) } })
      .catch(cause => { if (!cancelled) setError(errorMessage(cause)) })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [query, deleted, refresh])

  const normalizedSearch = search.trim().toLowerCase()
  const visibleItems = normalizedSearch
    ? items.filter(project =>
        project.title.toLowerCase().includes(normalizedSearch) ||
        project.repository_url.toLowerCase().includes(normalizedSearch) ||
        (project.description || '').toLowerCase().includes(normalizedSearch),
      )
    : items

  async function create(event: React.FormEvent) {
    event.preventDefault()
    if (flight.current) return
    flight.current = true; setBusy(true); setError('')
    try {
      const created = await productRequest<Project>('/projects', 'POST', { title, repository_url: url, description: '' })
      setTitle(''); setUrl(''); setShowCreate(false); setLoading(true); setItems([]); setCursor(null); setRefresh(value => value + 1)
      navigate(`/app/projects/${created.id}`)
    } catch (cause) { setError(errorMessage(cause)) }
    finally { flight.current = false; setBusy(false) }
  }

  async function more() {
    if (!cursor || loading) return
    const generation = sequence.current
    setLoading(true)
    try {
      const page = await productRequest<Page>(`/projects?search=${encodeURIComponent(query)}&archived=false&deleted=${deleted}&cursor=${encodeURIComponent(cursor)}`)
      if (generation === sequence.current) { setItems(old => [...old, ...page.items]); setCursor(page.next_cursor ?? null) }
    } catch (cause) { if (generation === sequence.current) setError(errorMessage(cause)) }
    finally { if (generation === sequence.current) setLoading(false) }
  }

  async function manage(project: Project, action: 'delete' | 'recover' | 'purge') {
    if (flight.current) return
    flight.current = true; setBusy(true); setError(''); setNotice('')
    try {
      const endpoint =
        action === 'delete'
          ? `/projects/${project.id}`
          : action === 'purge'
            ? `/projects/${project.id}?permanent=true`
            : `/projects/${project.id}/recover`
      const method = action === 'recover' ? 'POST' : 'DELETE'
      await productRequest(endpoint, method, { version: project.version })
      setNotice(
        action === 'delete'
          ? `Đã chuyển “${project.title}” vào Thùng rác. Bạn có thể khôi phục tại mục Thùng rác ở thanh bên.`
          : action === 'purge'
            ? `Đã xóa vĩnh viễn dự án “${project.title}”.`
            : `Đã khôi phục “${project.title}” về danh sách dự án.`
      )
      notifyRefresh()
      setItems([]); setCursor(null); setLoading(true); setRefresh(old => old + 1)
    } catch (cause) { setError(errorMessage(cause)) }
    finally { flight.current = false; setBusy(false) }
  }

  return <section className="projects-page"><p className="eyebrow">{deleted ? 'KHÔI PHỤC DỰ ÁN' : 'KHÔNG GIAN REPOSITORY'}</p>
    <div className="page-title-row"><div><h1>{deleted ? 'Thùng rác' : 'Dự án của tôi'}</h1><p>{deleted ? 'Các dự án đã xóa được giữ lại để bạn khôi phục hoặc xóa vĩnh viễn.' : 'Khám phá cấu trúc, lưu phân tích và tiếp tục công việc trên repo của bạn.'}</p></div>
      {!deleted && <button className="primary-button" onClick={() => setShowCreate(value => !value)} aria-expanded={showCreate}>{showCreate ? 'Đóng form' : '+ Tạo dự án'}</button>}</div>
    {error && <FormNotice error>{error}</FormNotice>}
    {notice && <FormNotice>{notice}</FormNotice>}
    {!deleted && showCreate && <form className="auth-card project-create" onSubmit={create} aria-busy={busy}><h2>Dự án mới</h2>
      <label htmlFor="project-title">Tên dự án</label><input id="project-title" value={title} onChange={e => setTitle(e.target.value)} required maxLength={120} disabled={busy} />
      <label htmlFor="project-url">URL repo GitHub public</label><input id="project-url" type="url" value={url} onChange={e => setUrl(e.target.value)} required maxLength={240} placeholder="https://github.com/owner/repository" disabled={busy} />
      <p className="field-hint">Chỉ tiếp nhận repo kiến trúc Microservices / đa dịch vụ (nhiều service độc lập, Docker Compose, nhiều Dockerfile hoặc Kubernetes). Tối đa 20 dự án đang hoạt động.</p>
      <button className="primary-button" disabled={busy}>{busy ? 'Đang kiểm tra và tạo…' : 'Tạo dự án'}</button></form>}
    <p className="field-hint">{deleted ? 'Dự án đã xóa được giữ để khôi phục hoặc xóa vĩnh viễn; không tính vào giới hạn 20 dự án hoạt động.' : 'Mở dự án để khám phá mã nguồn, hoặc chọn Sửa dự án để quản lý thông tin và repo.'}</p>
    <form className="project-filters" onSubmit={event => { event.preventDefault(); const trimmed = search.trim(); if (query !== trimmed) { setError(''); setCursor(null); setQuery(trimmed) } }}>
      <label htmlFor="project-search">Tìm dự án</label><input id="project-search" type="search" value={search} onChange={e => setSearch(e.target.value)} maxLength={120} placeholder="Nhập tên dự án hoặc repo để lọc ngay…" />
      <button disabled={busy}>Tìm kiếm</button>
    </form>
    {loading && items.length === 0 && <p role="status">Đang tải dự án…</p>}
    {!loading && !error && visibleItems.length === 0 && <div className="auth-card empty-workspace"><h2>{deleted ? 'Thùng rác trống' : 'Bắt đầu với repo đầu tiên'}</h2><p>{normalizedSearch ? 'Không có dự án khớp từ khóa.' : deleted ? 'Các dự án bạn xóa sẽ xuất hiện tại đây để khôi phục hoặc xóa vĩnh viễn.' : 'Tạo dự án bằng URL GitHub public để bắt đầu khám phá.'}</p></div>}
    <div className="project-grid">{visibleItems.map(project => {
      const isMember = project.access_role === 'member'
      return <article className="auth-card project-card" key={project.id}>
        <div className="project-card-meta">
          <span className="status-pill"><span className="status-dot" />{deleted ? 'Trong Thùng rác' : 'Đang hoạt động'}</span>
          {!deleted && <span className={`role-pill ${isMember ? 'is-member' : 'is-owner'}`}>{isMember ? `Thành viên${project.owner_display_name ? ` · bởi ${project.owner_display_name}` : ''}` : 'Chủ dự án'}</span>}
        </div>
        <div className="project-card-body">
          <h2>{deleted ? project.title : <Link to={`/app/projects/${project.id}`}>{project.title}</Link>}</h2>
          <p className="repository-url">{project.repository_url.replace('https://github.com/', '')}</p>
          {project.description && <p className="project-card-desc">{project.description}</p>}
        </div>
        <div className="project-card-actions">{deleted ? <div className="project-owner-actions"><button disabled={busy} onClick={() => void manage(project, 'recover')}>Khôi phục dự án</button><button className="project-danger" disabled={busy} onClick={() => setPurging(project)}>Xóa vĩnh viễn</button></div> : <><Link className="text-link project-open-link" to={`/app/projects/${project.id}`}>Mở dự án →</Link>{!isMember && <div className="project-owner-actions"><Link className="secondary-action" to={`/app/projects/${project.id}?section=settings`}>Sửa dự án</Link><button className="project-danger" disabled={busy} onClick={() => setDeleting(project)}>Xóa dự án</button></div>}</>}</div></article>
    })}</div>
    {cursor && <button disabled={loading} onClick={() => void more()}>Tải thêm dự án</button>}
    <ConfirmDialog open={deleting !== null} title="Xóa dự án?" confirmLabel="Chuyển vào Thùng rác" onClose={() => setDeleting(null)} onConfirm={() => { const item = deleting; setDeleting(null); if (item) void manage(item, 'delete') }}>Dự án “{deleting?.title}” sẽ bị ẩn khỏi danh sách hoạt động. Bạn có thể khôi phục từ Thùng rác; lịch sử và ngân sách AI được giữ nguyên.</ConfirmDialog>
    <ConfirmDialog open={purging !== null} title="Xóa vĩnh viễn dự án?" confirmLabel="Xóa vĩnh viễn" onClose={() => setPurging(null)} onConfirm={() => { const item = purging; setPurging(null); if (item) void manage(item, 'purge') }}>Dự án “{purging?.title}” sẽ bị xóa hẳn khỏi Thùng rác, gỡ thành viên, thông báo và không thể khôi phục lại. Bạn có chắc muốn xóa vĩnh viễn không?</ConfirmDialog>
  </section>
}

export function ProjectDetail() {
  const { projectId } = useParams()
  return <ProjectWorkspace key={projectId} projectId={projectId} />
}

function ProjectWorkspace({ projectId }: { projectId: string | undefined }) {
  const navigate = useNavigate()
  const [searchParams, setSearchParams] = useSearchParams()
  const section = searchParams.get('section') ?? 'explorer'
  const [project, setProject] = useState<Project | null>(null)
  const [activity, setActivity] = useState<ActivityPage | null>(null)
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [url, setUrl] = useState('')
  const [notice, setNotice] = useState('')
  const [confirmation, setConfirmation] = useState<'archive' | 'delete' | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [refresh, setRefresh] = useState(0)
  const flight = useRef(false)
  useEffect(() => {
    if (section !== 'assistant' || !project) return
    setSearchParams(previous => { const next = new URLSearchParams(previous); next.set('section', 'explorer'); next.set('mode', 'architecture'); return next }, { replace: true })
  }, [section, project, setSearchParams])
  useEffect(() => {
    let cancelled = false
    productRequest<Project>(`/projects/${projectId}`)
      .then(data => {
        if (!cancelled) {
          setProject(data); setTitle(data.title); setDescription(data.description); setUrl(data.repository_url); setError('')
          window.dispatchEvent(new CustomEvent('sr:project-loaded', { detail: { id: data.id, title: data.title, repo: data.repository_url.replace('https://github.com/', '') } }))
        }
      })
      .catch(cause => { if (!cancelled) setError(errorMessage(cause)) })
    return () => { cancelled = true }
  }, [projectId, refresh])
  useEffect(() => {
    if (section !== 'activity') return
    let cancelled = false
    productRequest<ActivityPage>(`/projects/${projectId}/activity`)
      .then(events => { if (!cancelled) setActivity(events) })
      .catch(cause => { if (!cancelled) setError(errorMessage(cause)) })
    return () => { cancelled = true }
  }, [projectId, refresh, section, project?.version])

  async function mutate(action: 'update' | 'archive' | 'restore' | 'delete') {
    if (!project || flight.current) return
    flight.current = true; setBusy(true); setError(''); setNotice('')
    try {
      if (action === 'delete') {
        await productRequest(`/projects/${project.id}`, 'DELETE', { version: project.version })
        navigate('/app/projects', { replace: true, state: { notice: `Đã chuyển “${project.title}” vào Thùng rác. Bạn có thể khôi phục tại tab Thùng rác.` } })
        return
      }
      const data = await productRequest<Project>(`/projects/${project.id}${action === 'update' ? '' : '/' + action}`, action === 'update' ? 'PATCH' : 'POST', {
        version: project.version, ...(action === 'update' ? { title, description, ...(url !== project.repository_url ? { repository_url: url } : {}) } : {}),
      })
      if (data.repository_url !== project.repository_url) setSearchParams({ section: 'settings' })
      setProject(data); setTitle(data.title); setDescription(data.description); setUrl(data.repository_url)
      setNotice(action === 'update' ? 'Đã lưu thay đổi dự án thành công.' : action === 'archive' ? 'Đã lưu trữ dự án. Lịch sử vẫn được giữ; khôi phục để tiếp tục phân tích.' : 'Đã khôi phục dự án. Bạn có thể tiếp tục phân tích.')
    } catch (cause) { setError(errorMessage(cause)) }
    finally { flight.current = false; setBusy(false) }
  }
  async function moreActivity() {
    if (!activity?.next_cursor || flight.current) return
    flight.current = true; setBusy(true)
    try { const page = await productRequest<ActivityPage>(`/projects/${projectId}/activity?cursor=${encodeURIComponent(activity.next_cursor)}`); setActivity(old => old ? { items: [...old.items, ...page.items], next_cursor: page.next_cursor } : page) }
    catch (cause) { setError(errorMessage(cause)) }
    finally { flight.current = false; setBusy(false) }
  }
  return <section className="project-detail">
    {error && <FormNotice error>{error}</FormNotice>}
    {error && <button disabled={busy} onClick={() => setRefresh(old => old + 1)}>Tải lại dự án</button>}
    {notice && <div className="project-feedback"><FormNotice>{notice}</FormNotice><button type="button" aria-label="Đóng thông báo" onClick={() => setNotice('')}>×</button></div>}
    {!project || project.id !== projectId ? !error && <p role="status">Đang tải dự án…</p> : (() => {
      const role: 'owner' | 'member' = project.access_role === 'member' ? 'member' : 'owner'
      const isOwner = role === 'owner'
      const isSettings = section === 'settings' || section === 'activity'
      return <RepositorySyncProvider key={`${project.id}:${project.repository_url}`} projectId={project.id} archived={project.archived}>
        <div className={`project-heading${isSettings ? ' is-settings' : ''}`}>
          <div className="project-heading-identity">
            {isSettings ? <p className="eyebrow">CÀI ĐẶT DỰ ÁN</p> : project.archived && <p className="eyebrow">Dự án đã lưu trữ</p>}
            <div className="project-heading-title">
              <h1>{isSettings ? `Cài đặt — ${project.title}` : project.title}</h1>
              <span className={`role-pill ${isOwner ? 'is-owner' : 'is-member'}`}>{isOwner ? 'Chủ dự án' : `Thành viên${project.owner_display_name ? ` · bởi ${project.owner_display_name}` : ''}`}</span>
            </div>
            <p className="repository-url">{project.repository_url.replace('https://github.com/', '')}</p>
          </div>
          {isSettings
            ? <button type="button" className="secondary-action" onClick={() => setSearchParams(previous => { const next = new URLSearchParams(previous); next.set('section', 'explorer'); return next })}>← Quay lại dự án</button>
            : <RepositorySyncBanner />}
        </div>
        {project.archived && <FormNotice>Dự án đã lưu trữ: bạn vẫn xem và xuất lịch sử. Vào Cài đặt bên thanh trái để khôi phục trước khi tạo phân tích mới.</FormNotice>}
        {!isSettings && <nav className="project-sections" aria-label="Các phần của dự án">{[['architecture', 'Kiến trúc'], ['structure', 'Cấu trúc'], ['dependencies', 'Thay đổi & ảnh hưởng']].map(([mode, label]) => <button key={mode} type="button" aria-pressed={section === 'explorer' && (searchParams.get('mode') ?? 'architecture') === mode} onClick={() => setSearchParams(previous => { const next = new URLSearchParams(previous); next.set('section', 'explorer'); next.set('mode', mode!); next.delete('job'); next.delete('scope'); next.delete('path'); next.delete('legacy'); if (mode === 'architecture') next.delete('commit'); return next })}>{label}</button>)}{[['updates', 'Nhật ký thay đổi'], ['members', 'Thành viên'], ...(isOwner ? [['runs', 'Lịch sử']] : [])].map(([value, label]) => <button key={value} type="button" aria-pressed={section === value} onClick={() => setSearchParams(previous => { const next = new URLSearchParams(previous); next.set('section', value ?? 'explorer'); return next })}>{label}</button>)}</nav>}
        {section === 'explorer' && <Explorer key={project.repository_url} embedded archived={project.archived} role={role} />}
        {section === 'updates' && <CommitFeed key={project.id} projectId={project.id} role={role} archived={project.archived} />}
        {section === 'members' && <ProjectMembers key={project.id} projectId={project.id} role={role} archived={project.archived} onLeft={() => navigate('/app/projects', { replace: true, state: { notice: `Bạn đã rời khỏi dự án “${project.title}”.` } })} />}
        {isOwner && section === 'runs' && <><ResumeLink projectId={project.id} /><ProjectRuns key={project.id} projectId={project.id} archived={project.archived} /></>}
        {!isOwner && isSettings && <FormNotice>Chỉ chủ dự án mới có quyền thay đổi cài đặt cho dự án này.</FormNotice>}
        {isOwner && section === 'settings' && <><details className="auth-card"><summary>Công cụ nâng cao</summary><p>Thử sửa một file hoặc so sánh các phương án trước khi thay đổi mã nguồn.</p><Link to={`/app/projects/${project.id}/what-if`}>Thử thay đổi và so sánh phương án</Link><ProjectTracking project={project.id} archived={project.archived} /></details><button type="button" onClick={() => setSearchParams(previous => { const next = new URLSearchParams(previous); next.set('section', 'activity'); return next })}>Xem hoạt động của dự án</button><form className="auth-card project-create" onSubmit={event => { event.preventDefault(); void mutate('update') }} aria-busy={busy}>
          <h2>Thông tin dự án</h2><label htmlFor="edit-title">Tên dự án</label><input id="edit-title" value={title} onChange={e => setTitle(e.target.value)} required maxLength={120} disabled={busy} />
          <label htmlFor="edit-repository">URL repo GitHub public</label><input id="edit-repository" type="url" value={url} onChange={e => setUrl(e.target.value)} required maxLength={240} disabled={busy || project.repository_locked} aria-describedby="edit-repository-hint" />
          <p id="edit-repository-hint" className="field-hint">{project.repository_locked ? 'Dự án đã có dữ liệu phân tích hoặc lịch sử. Hãy tạo dự án mới nếu muốn dùng repo khác để giữ đúng nguồn kết quả.' : 'Bạn có thể đổi đường dẫn GitHub trước khi dự án có dữ liệu phân tích, theo dõi hoặc lịch sử.'} <Link to="/app/projects?create=1">Tạo dự án mới</Link></p>
          <div className="dialog-actions"><button className="primary-button" disabled={busy || (title === project.title && url === project.repository_url)}>{busy ? 'Đang lưu…' : 'Lưu thay đổi'}</button></div></form>
          <section className="auth-card project-lifecycle project-delete-zone"><h2>Xóa dự án</h2><p>Chuyển dự án vào Thùng rác, dừng theo dõi tự động và ẩn dữ liệu khỏi khu vực làm việc. Có thể khôi phục tại mục Thùng rác ở thanh bên; lịch sử và ngân sách AI được giữ nguyên.</p><button type="button" className="project-danger" disabled={busy} onClick={() => setConfirmation('delete')}>Xóa dự án</button></section></>}
        {isOwner && section === 'activity' && <div className="auth-card activity-card"><h2>Hoạt động gần đây</h2>{!activity && <p role="status">Đang tải hoạt động…</p>}<ul>{activity?.items.map(item => <li key={item.id}><span>{activityLabel(item.action)}</span><time dateTime={item.created_at}>{new Date(item.created_at).toLocaleString('vi-VN')}</time></li>)}</ul>{activity?.next_cursor && <button disabled={busy} onClick={() => void moreActivity()}>Tải thêm hoạt động</button>}</div>}
      </RepositorySyncProvider>
    })()}
    <ConfirmDialog open={confirmation !== null} title={confirmation === 'delete' ? 'Xóa dự án?' : 'Lưu trữ dự án?'} confirmLabel={confirmation === 'delete' ? 'Chuyển vào Thùng rác' : 'Xác nhận lưu trữ'} onClose={() => setConfirmation(null)} onConfirm={() => { const action = confirmation; setConfirmation(null); if (action) void mutate(action) }}>{confirmation === 'delete' ? `Chuyển “${project?.title}” vào Thùng rác. Dự án không còn truy cập được cho đến khi khôi phục. Lịch sử và ngân sách AI được giữ nguyên.` : `Tạm ngừng sử dụng “${project?.title}”. Bạn vẫn xem và xuất lịch sử, và có thể khôi phục để tiếp tục.`}</ConfirmDialog>
  </section>
}
