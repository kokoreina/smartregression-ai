import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import type { components } from '../../types/generated'
import { AccountError, productRequest } from '../auth/authClient'
import { FormNotice } from '../auth/AuthViews'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { Explorer } from '../explorer/Explorer'
import { ResumeLink } from '../explorer/Notes'
import { CommitFeed } from './CommitFeed'
import { ProjectMembers } from './ProjectMembers'
import { ProjectSettingsView } from './ProjectSettingsView'
import { RepositorySyncBanner, RepositorySyncProvider } from './RepositorySync'
import { ProjectRuns } from './Runs'
import { notifyRefresh } from './notificationEvents'
import './projects.css'

type Project = components['schemas']['Project']
type Page = components['schemas']['ProjectPage']
type NotificationPage = components['schemas']['CommitNotificationPage']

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
      microservice_architecture_required:
        'Dự án này không phải là dự án microservice, vui lòng chọn một dự án khác.',
    }
    const message = messages[error.code]
    if (message) return message
  }
  return error instanceof Error ? error.message : 'Không thể hoàn tất yêu cầu.'
}

function repoSlugOf(repositoryUrl: string): string {
  return repositoryUrl.replace(/^https?:\/\/github\.com\//i, '').replace(/\.git$/i, '')
}

function normalizeGithubUrl(raw: string): string {
  const trimmed = raw.trim()
  if (!trimmed) return ''
  if (/^https?:\/\//i.test(trimmed)) return trimmed
  const cleaned = trimmed.replace(/^github\.com\//i, '').replace(/^\/+/, '').replace(/\.git$/i, '')
  return `https://github.com/${cleaned}`
}

function formatRelativeTime(iso: string | undefined, nowMs: number): string {
  if (!iso) return ''
  const ts = Date.parse(iso)
  if (Number.isNaN(ts)) return ''
  const diffSec = Math.max(0, Math.floor((nowMs - ts) / 1000))
  if (diffSec < 60) return 'Vừa xong'
  const diffMin = Math.floor(diffSec / 60)
  if (diffMin < 60) return `${diffMin} phút trước`
  const diffHour = Math.floor(diffMin / 60)
  if (diffHour < 24) return `${diffHour} giờ trước`
  const diffDay = Math.floor(diffHour / 24)
  if (diffDay === 1) return 'Hôm qua'
  if (diffDay < 30) return `${diffDay} ngày trước`
  return new Date(ts).toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit', year: 'numeric' })
}

function FolderIcon({ size = 15 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.93a2 2 0 0 1-1.66-.9l-.82-1.2A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13c0 1.1.9 2 2 2Z" />
    </svg>
  )
}

function TrashIcon({ size = 14 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M3 6h18" />
      <path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6" />
      <path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2" />
    </svg>
  )
}

function SearchIcon() {
  return (
    <svg className="sr-search-ico" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <circle cx="11" cy="11" r="8" />
      <path d="m21 21-4.3-4.3" />
    </svg>
  )
}

export function Projects({ mode = 'projects' }: { mode?: 'projects' | 'trash' }) {
  const navigate = useNavigate()
  const location = useLocation()
  const deleted = mode === 'trash'

  const [items, setItems] = useState<Project[]>([])
  const [cursor, setCursor] = useState<string | null>(null)
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [roleFilter, setRoleFilter] = useState<'all' | 'owner' | 'member'>('all')
  const [viewMode, setViewMode] = useState<'grid' | 'list'>('grid')
  const [alertMetaByProject, setAlertMetaByProject] = useState<
    Record<string, { focusCount: number; unreadCount: number; latestActivity: string }>
  >({})
  const [nowMs, setNowMs] = useState(() => Date.now())

  const [notice, setNotice] = useState<string>(location.state?.notice ?? '')
  const [deleting, setDeleting] = useState<Project | null>(null)
  const [purging, setPurging] = useState<Project | null>(null)
  const [emptyTrashConfirm, setEmptyTrashConfirm] = useState(false)
  const [menuState, setMenuState] = useState<{ project: Project; top: number; left: number } | null>(null)

  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [createError, setCreateError] = useState('')
  const [title, setTitle] = useState('')
  const [url, setUrl] = useState('')
  const [showCreate, setShowCreate] = useState(() => !deleted && new URLSearchParams(location.search).get('create') === '1')
  const [refresh, setRefresh] = useState(0)

  const closeCreateModal = () => {
    setShowCreate(false)
    setCreateError('')
  }

  const flight = useRef(false)
  const sequence = useRef(0)
  const searchInputRef = useRef<HTMLInputElement | null>(null)

  useEffect(() => {
    const timer = window.setInterval(() => setNowMs(Date.now()), 60000)
    return () => window.clearInterval(timer)
  }, [])

  // Keyboard shortcuts: '/' focuses search, Escape closes modal/menu
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      const tag = (document.activeElement?.tagName ?? '').toUpperCase()
      if (event.key === '/' && tag !== 'INPUT' && tag !== 'TEXTAREA') {
        event.preventDefault()
        searchInputRef.current?.focus()
        searchInputRef.current?.select()
      } else if (event.key === 'Escape') {
        setMenuState(null)
        setShowCreate(false)
        setCreateError('')
      }
    }
    const onGlobalClick = () => setMenuState(null)
    window.addEventListener('keydown', onKeyDown)
    window.addEventListener('click', onGlobalClick)
    return () => {
      window.removeEventListener('keydown', onKeyDown)
      window.removeEventListener('click', onGlobalClick)
    }
  }, [])

  // Debounce server search query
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

  // Load projects / trash list
  useEffect(() => {
    const generation = ++sequence.current
    let cancelled = false
    productRequest<Page>(`/projects?search=${encodeURIComponent(query)}&archived=false&deleted=${deleted}`)
      .then(page => {
        if (!cancelled && generation === sequence.current) {
          setItems(page.items)
          setCursor(page.next_cursor ?? null)
        }
      })
      .catch(cause => {
        if (!cancelled) setError(errorMessage(cause))
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => { cancelled = true }
  }, [query, deleted, refresh])

  // Load real unread alerts & latest activity per project (matches Dashboard.tsx)
  useEffect(() => {
    if (deleted) return
    let live = true
    const loadAlerts = () => {
      fetch('/api/v1/notifications?limit=50', { credentials: 'same-origin', cache: 'no-store' })
        .then(res => (res.ok ? (res.json() as Promise<NotificationPage>) : null))
        .then(page => {
          if (!live || !page || !Array.isArray(page.items)) return
          const map: Record<string, { focusCount: number; unreadCount: number; latestActivity: string }> = {}
          for (const item of page.items) {
            const entry = map[item.project_id] ?? { focusCount: 0, unreadCount: 0, latestActivity: '' }
            if (!item.read_at) {
              entry.unreadCount += 1
              if (item.touches_my_scope) entry.focusCount += 1
            }
            const stamp = item.commits[0]?.date || item.created_at
            if (stamp && (!entry.latestActivity || stamp > entry.latestActivity)) {
              entry.latestActivity = stamp
            }
            map[item.project_id] = entry
          }
          setAlertMetaByProject(map)
        })
        .catch(() => {})
    }
    loadAlerts()
    window.addEventListener('sr:notifications-refresh', loadAlerts)
    return () => {
      live = false
      window.removeEventListener('sr:notifications-refresh', loadAlerts)
    }
  }, [deleted, refresh])

  const normalizedSearch = search.trim().toLowerCase()
  const visibleItems = useMemo(() => {
    return items.filter(project => {
      if (!deleted) {
        const isMember = project.access_role === 'member'
        if (roleFilter === 'owner' && isMember) return false
        if (roleFilter === 'member' && !isMember) return false
      }
      if (!normalizedSearch) return true
      return (
        project.title.toLowerCase().includes(normalizedSearch) ||
        project.repository_url.toLowerCase().includes(normalizedSearch) ||
        (project.description || '').toLowerCase().includes(normalizedSearch)
      )
    })
  }, [items, deleted, roleFilter, normalizedSearch])

  async function create(event: React.FormEvent) {
    event.preventDefault()
    if (flight.current) return
    const normalizedUrl = normalizeGithubUrl(url)
    if (!title.trim() || !normalizedUrl) return
    flight.current = true
    setBusy(true)
    setCreateError('')
    try {
      const created = await productRequest<Project>('/projects', 'POST', {
        title: title.trim(),
        repository_url: normalizedUrl,
        description: '',
      })
      setTitle('')
      setUrl('')
      closeCreateModal()
      setLoading(true)
      setItems([])
      setCursor(null)
      setRefresh(value => value + 1)
      navigate(`/app/projects/${created.id}`)
    } catch (cause) {
      setCreateError(errorMessage(cause))
    } finally {
      flight.current = false
      setBusy(false)
    }
  }

  async function more() {
    if (!cursor || loading) return
    const generation = sequence.current
    setLoading(true)
    try {
      const page = await productRequest<Page>(
        `/projects?search=${encodeURIComponent(query)}&archived=false&deleted=${deleted}&cursor=${encodeURIComponent(cursor)}`,
      )
      if (generation === sequence.current) {
        setItems(old => [...old, ...page.items])
        setCursor(page.next_cursor ?? null)
      }
    } catch (cause) {
      if (generation === sequence.current) setError(errorMessage(cause))
    } finally {
      if (generation === sequence.current) setLoading(false)
    }
  }

  async function manage(project: Project, action: 'delete' | 'recover' | 'purge') {
    if (flight.current) return
    flight.current = true
    setBusy(true)
    setError('')
    setNotice('')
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
          ? `Đã đưa dự án “${project.title}” vào Thùng rác.`
          : action === 'purge'
            ? `Đã xóa vĩnh viễn dự án “${project.title}”.`
            : `Đã khôi phục dự án “${project.title}”.`,
      )
      notifyRefresh()
      setItems([])
      setCursor(null)
      setLoading(true)
      setRefresh(old => old + 1)
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      flight.current = false
      setBusy(false)
    }
  }

  async function emptyAllTrash() {
    if (flight.current || items.length === 0) return
    flight.current = true
    setBusy(true)
    setError('')
    setNotice('')
    let removed = 0
    const failed: string[] = []
    try {
      for (const project of items) {
        try {
          await productRequest(`/projects/${project.id}?permanent=true`, 'DELETE', { version: project.version })
          removed += 1
        } catch {
          failed.push(project.title)
        }
      }
      if (failed.length > 0) {
        setError(`Không thể xóa vĩnh viễn: ${failed.join(', ')}.`)
      }
      if (removed > 0) {
        setNotice(`Đã xóa vĩnh viễn ${removed} dự án khỏi Thùng rác.`)
      }
      notifyRefresh()
      setItems([])
      setCursor(null)
      setLoading(true)
      setRefresh(old => old + 1)
    } finally {
      flight.current = false
      setBusy(false)
    }
  }

  function openContextMenu(event: React.MouseEvent<HTMLButtonElement>, project: Project) {
    event.stopPropagation()
    const rect = event.currentTarget.getBoundingClientRect()
    const menuWidth = 184
    const menuHeight = 132
    const left = Math.max(12, Math.min(rect.right - menuWidth, window.innerWidth - menuWidth - 12))
    const top = Math.min(rect.bottom + 6, window.innerHeight - menuHeight - 12)
    setMenuState(prev => (prev?.project.id === project.id ? null : { project, top, left }))
  }

  function trackSpotlight(event: React.MouseEvent<HTMLElement>) {
    const rect = event.currentTarget.getBoundingClientRect()
    event.currentTarget.style.setProperty('--mx', `${event.clientX - rect.left}px`)
    event.currentTarget.style.setProperty('--my', `${event.clientY - rect.top}px`)
  }

  // ==================== TRASH VIEW ====================
  if (deleted) {
    return (
      <section className="sr-trash-shell" aria-label="Thùng rác">
        <div className="sr-trash-header">
          <div>
            <div className="sr-page-title-group">
              <h1>Thùng rác</h1>
              <span className="sr-count-mono">({visibleItems.length})</span>
            </div>
            <p className="sr-page-sub">Không tính vào giới hạn 20 dự án hoạt động.</p>
          </div>

          <div className="sr-trash-header-actions">
            <div className="sr-search-box is-compact">
              <SearchIcon />
              <input
                ref={searchInputRef}
                type="text"
                aria-label="Lọc trong thùng rác"
                value={search}
                onChange={e => setSearch(e.target.value)}
                maxLength={120}
                placeholder="Lọc trong thùng rác..."
              />
              <kbd aria-hidden="true">/</kbd>
            </div>

            {items.length > 0 && (
              <button
                type="button"
                className="sr-ui-btn is-danger"
                disabled={busy}
                onClick={() => setEmptyTrashConfirm(true)}
              >
                Dọn sạch thùng rác
              </button>
            )}
          </div>
        </div>

        {error && <FormNotice error>{error}</FormNotice>}
        {notice && <FormNotice>{notice}</FormNotice>}

        <div className="sr-trash-list-wrap">
          {loading && items.length === 0 ? (
            <div className="sr-empty-box" role="status">Đang tải thùng rác…</div>
          ) : items.length === 0 ? (
            <div className="sr-empty-box">
              <div className="sr-empty-icon"><TrashIcon size={36} /></div>
              <p className="sr-empty-title">Thùng rác trống</p>
              <p className="sr-empty-sub">Các dự án đã xóa sẽ xuất hiện tại đây để khôi phục hoặc xóa vĩnh viễn khi cần.</p>
            </div>
          ) : visibleItems.length === 0 ? (
            <div className="sr-empty-box">
              <p className="sr-empty-title">Không tìm thấy dự án nào trong thùng rác.</p>
            </div>
          ) : (
            <ul className="sr-trash-list">
              {visibleItems.map(project => (
                <li className="sr-trash-row" key={project.id}>
                  <div className="sr-trash-row-id">
                    <div className="sr-folder-box is-muted">
                      <FolderIcon size={15} />
                    </div>
                    <div className="sr-trash-row-text">
                      <div className="sr-trash-row-name">{project.title}</div>
                      <div className="sr-trash-row-repo">{repoSlugOf(project.repository_url)}</div>
                    </div>
                  </div>

                  <div className="sr-trash-row-time">
                    Đã xóa · {formatRelativeTime(project.updated_at, nowMs)}
                  </div>

                  <div className="sr-trash-row-actions">
                    <button
                      type="button"
                      className="sr-ui-btn is-restore"
                      disabled={busy}
                      onClick={() => void manage(project, 'recover')}
                    >
                      Khôi phục
                    </button>
                    <button
                      type="button"
                      className="sr-ui-icon-btn is-danger"
                      title="Xóa vĩnh viễn"
                      aria-label={`Xóa vĩnh viễn ${project.title}`}
                      disabled={busy}
                      onClick={() => setPurging(project)}
                    >
                      <TrashIcon size={14} />
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>

        {cursor && (
          <div className="sr-load-more-row">
            <button type="button" className="sr-ui-btn" disabled={loading} onClick={() => void more()}>
              {loading ? 'Đang tải…' : 'Tải thêm'}
            </button>
          </div>
        )}

        <ConfirmDialog
          open={purging !== null}
          title="Xóa vĩnh viễn dự án?"
          confirmLabel="Xóa vĩnh viễn"
          onClose={() => setPurging(null)}
          onConfirm={() => {
            const item = purging
            setPurging(null)
            if (item) void manage(item, 'purge')
          }}
        >
          Dự án “{purging?.title}” sẽ bị xóa hẳn khỏi Thùng rác, gỡ thành viên, thông báo và không thể khôi phục lại.
        </ConfirmDialog>

        <ConfirmDialog
          open={emptyTrashConfirm}
          title="Dọn sạch thùng rác?"
          confirmLabel="Xóa vĩnh viễn tất cả"
          onClose={() => setEmptyTrashConfirm(false)}
          onConfirm={() => {
            setEmptyTrashConfirm(false)
            void emptyAllTrash()
          }}
        >
          Tất cả {items.length} dự án trong thùng rác sẽ bị xóa vĩnh viễn và không thể khôi phục.
        </ConfirmDialog>
      </section>
    )
  }

  // ==================== PROJECTS VIEW ====================
  return (
    <section className="sr-prj-shell" aria-label="Danh sách dự án">
      <div className="sr-prj-header">
        <div className="sr-page-title-group">
          <h1>Dự án</h1>
          <span className="sr-count-mono">({visibleItems.length})</span>
        </div>

        <button
          type="button"
          className="sr-ui-btn is-primary"
          onClick={() => {
            setCreateError('')
            setShowCreate(true)
          }}
        >
          <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M12 5v14M5 12h14" />
          </svg>
          <span>Tạo dự án</span>
        </button>
      </div>

      {/* Single-row Toolbar */}
      <div className="sr-prj-toolbar">
        <div className="sr-search-box">
          <SearchIcon />
          <input
            ref={searchInputRef}
            type="text"
            aria-label="Tìm dự án"
            value={search}
            onChange={e => setSearch(e.target.value)}
            maxLength={120}
            placeholder="Tìm theo tên dự án hoặc repo..."
          />
          <kbd aria-hidden="true">/</kbd>
        </div>

        <div className="sr-prj-toolbar-right">
          <div className="sr-seg-group" role="group" aria-label="Lọc theo vai trò">
            {([
              ['all', 'Tất cả'],
              ['owner', 'Làm chủ'],
              ['member', 'Tham gia'],
            ] as const).map(([value, label]) => (
              <button
                key={value}
                type="button"
                className={`sr-seg-btn${roleFilter === value ? ' is-active' : ''}`}
                aria-pressed={roleFilter === value}
                onClick={() => setRoleFilter(value)}
              >
                {label}
              </button>
            ))}
          </div>

          <div className="sr-view-toggle" role="group" aria-label="Chế độ hiển thị">
            <button
              type="button"
              className={`sr-view-btn${viewMode === 'grid' ? ' is-active' : ''}`}
              title="Dạng lưới"
              aria-label="Dạng lưới"
              aria-pressed={viewMode === 'grid'}
              onClick={() => setViewMode('grid')}
            >
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <rect x="3" y="3" width="7" height="7" rx="1" />
                <rect x="14" y="3" width="7" height="7" rx="1" />
                <rect x="3" y="14" width="7" height="7" rx="1" />
                <rect x="14" y="14" width="7" height="7" rx="1" />
              </svg>
            </button>
            <button
              type="button"
              className={`sr-view-btn${viewMode === 'list' ? ' is-active' : ''}`}
              title="Dạng danh sách"
              aria-label="Dạng danh sách"
              aria-pressed={viewMode === 'list'}
              onClick={() => setViewMode('list')}
            >
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <line x1="8" y1="6" x2="21" y2="6" />
                <line x1="8" y1="12" x2="21" y2="12" />
                <line x1="8" y1="18" x2="21" y2="18" />
                <line x1="3" y1="6" x2="3.01" y2="6" />
                <line x1="3" y1="12" x2="3.01" y2="12" />
                <line x1="3" y1="18" x2="3.01" y2="18" />
              </svg>
            </button>
          </div>
        </div>
      </div>

      {error && <FormNotice error>{error}</FormNotice>}
      {notice && <FormNotice>{notice}</FormNotice>}

      {loading && items.length === 0 ? (
        <div className="sr-empty-box" role="status">Đang tải dự án…</div>
      ) : visibleItems.length === 0 ? (
        <div className="sr-empty-box">
          <p className="sr-empty-title">
            {normalizedSearch || roleFilter !== 'all' ? 'Không tìm thấy dự án nào.' : 'Bắt đầu với repo đầu tiên'}
          </p>
          <p className="sr-empty-sub">
            {normalizedSearch || roleFilter !== 'all'
              ? 'Thử đổi từ khóa tìm kiếm, bộ lọc vai trò hoặc tạo dự án mới.'
              : 'Tạo dự án bằng URL repo GitHub public theo kiến trúc Microservices để bắt đầu phân tích.'}
          </p>
        </div>
      ) : viewMode === 'grid' ? (
        <div className="sr-prj-grid">
          {visibleItems.map(project => {
            const meta = alertMetaByProject[project.id]
            const focusCount = meta?.focusCount ?? 0
            const unreadCount = meta?.unreadCount ?? 0
            const slug = repoSlugOf(project.repository_url)
            const timeLabel = formatRelativeTime(meta?.latestActivity || project.updated_at, nowMs)
            return (
              <article
                key={project.id}
                className="sr-prj-card"
                onMouseMove={trackSpotlight}
                onClick={() => navigate(`/app/projects/${project.id}`)}
              >
                <div className="sr-prj-card-top">
                  <div className="sr-prj-card-id">
                    <div className="sr-folder-box">
                      <FolderIcon size={14} />
                    </div>
                    <h2 className="sr-prj-card-title">{project.title}</h2>
                  </div>

                  <button
                    type="button"
                    className="sr-more-btn"
                    title="Tùy chọn"
                    aria-label={`Tùy chọn cho ${project.title}`}
                    aria-haspopup="menu"
                    aria-expanded={menuState?.project.id === project.id}
                    onClick={e => openContextMenu(e, project)}
                  >
                    <svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
                      <circle cx="5" cy="12" r="1.7" />
                      <circle cx="12" cy="12" r="1.7" />
                      <circle cx="19" cy="12" r="1.7" />
                    </svg>
                  </button>
                </div>

                <p className="sr-prj-card-repo">{slug}</p>

                <div className="sr-prj-card-footer">
                  {focusCount > 0 ? (
                    <span className="sr-status-txt is-warn">
                      <span className="sr-dot is-warn" />
                      {focusCount} chạm vùng
                    </span>
                  ) : unreadCount > 0 ? (
                    <span className="sr-status-txt is-info">
                      <span className="sr-dot is-info" />
                      {unreadCount} mới
                    </span>
                  ) : (
                    <span className="sr-status-txt is-ok">
                      <span className="sr-dot is-ok" />
                      Ổn định
                    </span>
                  )}

                  <span className="sr-prj-card-time">
                    <span>{timeLabel}</span>
                    <span className="sr-card-arrow" aria-hidden="true">→</span>
                  </span>
                </div>
              </article>
            )
          })}
        </div>
      ) : (
        <div className="sr-prj-list-wrap">
          {visibleItems.map(project => {
            const meta = alertMetaByProject[project.id]
            const focusCount = meta?.focusCount ?? 0
            const unreadCount = meta?.unreadCount ?? 0
            const slug = repoSlugOf(project.repository_url)
            const timeLabel = formatRelativeTime(meta?.latestActivity || project.updated_at, nowMs)
            const isOwner = project.access_role !== 'member'
            return (
              <div
                key={project.id}
                className="sr-prj-list-row"
                role="button"
                tabIndex={0}
                onClick={() => navigate(`/app/projects/${project.id}`)}
                onKeyDown={e => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault()
                    navigate(`/app/projects/${project.id}`)
                  }
                }}
              >
                <div className="sr-prj-list-left">
                  <span className="sr-list-folder"><FolderIcon size={15} /></span>
                  <span className="sr-prj-list-name">{project.title}</span>
                  <span className="sr-prj-list-repo">{slug}</span>
                </div>

                <div className="sr-prj-list-right">
                  {focusCount > 0 ? (
                    <span className="sr-status-txt is-warn is-col">
                      <span className="sr-dot is-warn" />
                      {focusCount} chạm vùng
                    </span>
                  ) : unreadCount > 0 ? (
                    <span className="sr-status-txt is-info is-col">
                      <span className="sr-dot is-info" />
                      {unreadCount} mới
                    </span>
                  ) : (
                    <span className="sr-status-txt is-ok is-col">
                      <span className="sr-dot is-ok" />
                      Ổn định
                    </span>
                  )}

                  <span className="sr-prj-list-time">{timeLabel}</span>

                  <div className="sr-list-actions" onClick={e => e.stopPropagation()}>
                    {isOwner && (
                      <button
                        type="button"
                        className="sr-ui-btn is-sm"
                        onClick={() => navigate(`/app/projects/${project.id}?section=settings`)}
                      >
                        Cài đặt
                      </button>
                    )}
                    <button
                      type="button"
                      className="sr-more-btn"
                      aria-label={`Tùy chọn cho ${project.title}`}
                      onClick={e => openContextMenu(e, project)}
                    >
                      ⋯
                    </button>
                  </div>
                </div>
              </div>
            )
          })}
        </div>
      )}

      {cursor && (
        <div className="sr-load-more-row">
          <button type="button" className="sr-ui-btn" disabled={loading} onClick={() => void more()}>
            {loading ? 'Đang tải…' : 'Tải thêm dự án'}
          </button>
        </div>
      )}

      {/* Floating Context Menu */}
      {menuState && (
        <div
          className="sr-ctx-menu"
          role="menu"
          style={{ top: menuState.top, left: menuState.left }}
          onClick={e => e.stopPropagation()}
        >
          <button
            type="button"
            role="menuitem"
            onClick={() => {
              const target = menuState.project
              setMenuState(null)
              navigate(`/app/projects/${target.id}`)
            }}
          >
            Mở dự án
          </button>
          {menuState.project.access_role !== 'member' && (
            <>
              <button
                type="button"
                role="menuitem"
                onClick={() => {
                  const target = menuState.project
                  setMenuState(null)
                  navigate(`/app/projects/${target.id}?section=settings`)
                }}
              >
                Cài đặt dự án
              </button>
              <div className="sr-ctx-sep" />
              <button
                type="button"
                role="menuitem"
                className="is-danger"
                onClick={() => {
                  const target = menuState.project
                  setMenuState(null)
                  setDeleting(target)
                }}
              >
                Đưa vào thùng rác
              </button>
            </>
          )}
        </div>
      )}

      {/* Create Project Modal */}
      {showCreate && (
        <div className="sr-modal-backdrop" role="presentation" onClick={() => !busy && closeCreateModal()}>
          <div
            className="sr-modal-box"
            role="dialog"
            aria-modal="true"
            aria-labelledby="sr-create-title"
            onClick={e => e.stopPropagation()}
          >
            <div className="sr-modal-head">
              <h3 id="sr-create-title">Tạo dự án mới</h3>
              <button
                type="button"
                className="sr-ui-icon-btn"
                aria-label="Đóng"
                disabled={busy}
                onClick={closeCreateModal}
              >
                ×
              </button>
            </div>
            <form className="sr-modal-form" onSubmit={event => void create(event)} aria-busy={busy}>
              {createError && <FormNotice error>{createError}</FormNotice>}
              <div className="sr-set-field">
                <label htmlFor="project-title">Tên dự án</label>
                <input
                  id="project-title"
                  type="text"
                  value={title}
                  onChange={e => setTitle(e.target.value)}
                  placeholder="vd: petclinic-microservices"
                  required
                  maxLength={120}
                  disabled={busy}
                  autoFocus
                />
              </div>
              <div className="sr-set-field">
                <label htmlFor="project-url">URL hoặc slug repo GitHub public</label>
                <input
                  id="project-url"
                  type="text"
                  className="is-mono"
                  value={url}
                  onChange={e => setUrl(e.target.value)}
                  placeholder="vd: spring-petclinic/spring-petclinic-microservices"
                  required
                  maxLength={240}
                  disabled={busy}
                />
                <p className="sr-set-hint">
                  Chỉ tiếp nhận repo kiến trúc Microservices / đa dịch vụ (nhiều service, Docker Compose, nhiều Dockerfile hoặc Kubernetes). Tối đa 20 dự án hoạt động.
                </p>
              </div>
              <div className="sr-modal-actions">
                <button type="button" className="sr-ui-btn" disabled={busy} onClick={closeCreateModal}>
                  Hủy
                </button>
                <button type="submit" className="sr-ui-btn is-primary" disabled={busy}>
                  {busy ? 'Đang kiểm tra và tạo…' : 'Tạo dự án'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={deleting !== null}
        title="Đưa dự án vào thùng rác?"
        confirmLabel="Chuyển vào Thùng rác"
        onClose={() => setDeleting(null)}
        onConfirm={() => {
          const item = deleting
          setDeleting(null)
          if (item) void manage(item, 'delete')
        }}
      >
        Dự án “{deleting?.title}” sẽ bị ẩn khỏi danh sách hoạt động. Bạn có thể khôi phục từ Thùng rác; lịch sử và ngân sách AI được giữ nguyên.
      </ConfirmDialog>
    </section>
  )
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
  const [notice, setNotice] = useState('')
  const [confirmation, setConfirmation] = useState<'archive' | 'delete' | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [refresh, setRefresh] = useState(0)
  const flight = useRef(false)

  useEffect(() => {
    if (section !== 'assistant' || !project) return
    setSearchParams(
      previous => {
        const next = new URLSearchParams(previous)
        next.set('section', 'explorer')
        next.set('mode', 'architecture')
        return next
      },
      { replace: true },
    )
  }, [section, project, setSearchParams])

  useEffect(() => {
    let cancelled = false
    productRequest<Project>(`/projects/${projectId}`)
      .then(data => {
        if (!cancelled) {
          setProject(data)
          setError('')
          window.dispatchEvent(
            new CustomEvent('sr:project-loaded', {
              detail: { id: data.id, title: data.title, repo: repoSlugOf(data.repository_url) },
            }),
          )
        }
      })
      .catch(cause => {
        if (!cancelled) setError(errorMessage(cause))
      })
    return () => { cancelled = true }
  }, [projectId, refresh])

  async function mutate(
    action: 'update' | 'archive' | 'restore' | 'delete',
    updatePayload?: { title: string; description: string; repository_url?: string },
  ) {
    if (!project || flight.current) return
    flight.current = true
    setBusy(true)
    setError('')
    setNotice('')
    try {
      if (action === 'delete') {
        await productRequest(`/projects/${project.id}`, 'DELETE', { version: project.version })
        notifyRefresh()
        navigate('/app/projects', {
          replace: true,
          state: { notice: `Đã chuyển “${project.title}” vào Thùng rác. Bạn có thể khôi phục tại mục Thùng rác.` },
        })
        return
      }
      const body = {
        version: project.version,
        ...(action === 'update' && updatePayload ? updatePayload : {}),
      }
      const data = await productRequest<Project>(
        `/projects/${project.id}${action === 'update' ? '' : '/' + action}`,
        action === 'update' ? 'PATCH' : 'POST',
        body,
      )
      if (data.repository_url !== project.repository_url) {
        setSearchParams({ section: 'settings' })
      }
      setProject(data)
      window.dispatchEvent(
        new CustomEvent('sr:project-loaded', {
          detail: { id: data.id, title: data.title, repo: repoSlugOf(data.repository_url) },
        }),
      )
      setNotice(
        action === 'update'
          ? 'Đã lưu thay đổi dự án thành công.'
          : action === 'archive'
            ? 'Đã lưu trữ dự án. Lịch sử vẫn được giữ; khôi phục để tiếp tục phân tích.'
            : 'Đã khôi phục dự án. Bạn có thể tiếp tục phân tích.',
      )
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      flight.current = false
      setBusy(false)
    }
  }

  return (
    <section className="project-detail">
      {error && !project && <FormNotice error>{error}</FormNotice>}
      {error && !project && (
        <button type="button" className="sr-ui-btn" disabled={busy} onClick={() => setRefresh(old => old + 1)}>
          Tải lại dự án
        </button>
      )}
      {!project || project.id !== projectId ? (
        !error && <p role="status">Đang tải dự án…</p>
      ) : (() => {
        const role: 'owner' | 'member' = project.access_role === 'member' ? 'member' : 'owner'
        const isOwner = role === 'owner'
        const isSettings = section === 'settings' || section === 'activity'

        return (
          <RepositorySyncProvider key={`${project.id}:${project.repository_url}`} projectId={project.id} archived={project.archived}>
            {!isSettings && (
              <>
                {error && <FormNotice error>{error}</FormNotice>}
                {notice && (
                  <div className="project-feedback">
                    <FormNotice>{notice}</FormNotice>
                    <button type="button" aria-label="Đóng thông báo" onClick={() => setNotice('')}>×</button>
                  </div>
                )}
                <div className="project-heading">
                  <div className="project-heading-identity">
                    {project.archived && <p className="eyebrow">Dự án đã lưu trữ</p>}
                    <div className="project-heading-title">
                      <h1>{project.title}</h1>
                      <span className={`role-pill ${isOwner ? 'is-owner' : 'is-member'}`}>
                        {isOwner
                          ? 'Chủ dự án'
                          : `Thành viên${project.owner_display_name ? ` · bởi ${project.owner_display_name}` : ''}`}
                      </span>
                    </div>
                    <p className="repository-url">{repoSlugOf(project.repository_url)}</p>
                  </div>
                  <RepositorySyncBanner />
                </div>
                {project.archived && (
                  <FormNotice>
                    Dự án đã lưu trữ: bạn vẫn xem và xuất lịch sử. Vào Cài đặt bên thanh trái để khôi phục trước khi tạo phân tích mới.
                  </FormNotice>
                )}
                <nav className="project-sections" aria-label="Các phần của dự án">
                  {[
                    ['architecture', 'Kiến trúc'],
                    ['structure', 'Cấu trúc'],
                    ['dependencies', 'Thay đổi & ảnh hưởng'],
                  ].map(([mode, label]) => {
                    const active = section === 'explorer' && (searchParams.get('mode') ?? 'architecture') === mode
                    const next = new URLSearchParams(searchParams)
                    next.set('section', 'explorer')
                    next.set('mode', mode!)
                    next.delete('job')
                    next.delete('scope')
                    next.delete('path')
                    next.delete('legacy')
                    if (mode === 'architecture') next.delete('commit')
                    return (
                      <Link
                        key={mode}
                        to={`/app/projects/${project.id}?${next.toString()}`}
                        aria-current={active ? 'page' : undefined}
                        className={active ? 'is-active' : undefined}
                      >
                        {label}
                      </Link>
                    )
                  })}
                  {[
                    ['updates', 'Nhật ký thay đổi'],
                    ['members', 'Thành viên'],
                    ...(isOwner ? [['runs', 'Lịch sử']] : []),
                  ].map(([value, label]) => {
                    const active = section === value
                    const next = new URLSearchParams(searchParams)
                    next.set('section', value ?? 'explorer')
                    return (
                      <Link
                        key={value}
                        to={`/app/projects/${project.id}?${next.toString()}`}
                        aria-current={active ? 'page' : undefined}
                        className={active ? 'is-active' : undefined}
                      >
                        {label}
                      </Link>
                    )
                  })}
                </nav>
              </>
            )}

            {section === 'explorer' && <Explorer key={project.repository_url} embedded archived={project.archived} role={role} />}
            {section === 'updates' && <CommitFeed key={project.id} projectId={project.id} role={role} archived={project.archived} />}
            {section === 'members' && (
              <ProjectMembers
                key={project.id}
                projectId={project.id}
                projectTitle={project.title}
                repositorySlug={repoSlugOf(project.repository_url)}
                role={role}
                archived={project.archived}
                onLeft={() =>
                  navigate('/app/projects', {
                    replace: true,
                    state: { notice: `Bạn đã rời khỏi dự án “${project.title}”.` },
                  })
                }
              />
            )}
            {isOwner && section === 'runs' && (
              <>
                <ResumeLink projectId={project.id} />
                <ProjectRuns
                  key={project.id}
                  projectId={project.id}
                  projectTitle={project.title}
                  repositorySlug={repoSlugOf(project.repository_url)}
                  archived={project.archived}
                />
              </>
            )}

            {!isOwner && isSettings && (
              <div className="sr-set-shell">
                <div className="sr-set-header">
                  <div className="sr-set-header-id">
                    <h1>Cài đặt — {project.title}</h1>
                    <p className="sr-set-slug">{repoSlugOf(project.repository_url)}</p>
                  </div>
                  <button
                    type="button"
                    className="sr-ui-btn"
                    onClick={() =>
                      setSearchParams(previous => {
                        const next = new URLSearchParams(previous)
                        next.set('section', 'explorer')
                        return next
                      })
                    }
                  >
                    ← Quay lại dự án
                  </button>
                </div>
                <FormNotice>Chỉ chủ dự án mới có quyền thay đổi cài đặt cho dự án này.</FormNotice>
              </div>
            )}

            {isOwner && isSettings && (
              <ProjectSettingsView
                project={project}
                initialShowActivity={section === 'activity'}
                busy={busy}
                error={error}
                notice={notice}
                onSaveProject={payload => mutate('update', payload)}
                onRequestDelete={() => setConfirmation('delete')}
                onRestoreArchived={() => mutate('restore')}
                onBackToProject={() =>
                  setSearchParams(previous => {
                    const next = new URLSearchParams(previous)
                    next.set('section', 'explorer')
                    return next
                  })
                }
                onGoToMembers={() =>
                  setSearchParams(previous => {
                    const next = new URLSearchParams(previous)
                    next.set('section', 'members')
                    return next
                  })
                }
                onDismissNotice={() => setNotice('')}
              />
            )}
          </RepositorySyncProvider>
        )
      })()}

      <ConfirmDialog
        open={confirmation !== null}
        title={confirmation === 'delete' ? 'Đưa dự án vào thùng rác?' : 'Lưu trữ dự án?'}
        confirmLabel={confirmation === 'delete' ? 'Chuyển vào Thùng rác' : 'Xác nhận lưu trữ'}
        onClose={() => setConfirmation(null)}
        onConfirm={() => {
          const action = confirmation
          setConfirmation(null)
          if (action) void mutate(action)
        }}
      >
        {confirmation === 'delete'
          ? `Chuyển “${project?.title}” vào Thùng rác. Dự án sẽ tạm dừng quét AST cho đến khi khôi phục; lịch sử và ngân sách AI được giữ nguyên.`
          : `Tạm ngừng sử dụng “${project?.title}”. Bạn vẫn xem và xuất lịch sử, và có thể khôi phục để tiếp tục.`}
      </ConfirmDialog>
    </section>
  )
}
