import { useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { activityLabel } from '../../content/presentation'
import type { components } from '../../types/generated'
import { productRequest } from '../auth/authClient'
import { useAuth } from '../auth/authContext'
import { FormNotice } from '../auth/AuthViews'
import { useRepositorySync } from './repositorySyncContext'
import { notifyRefresh } from './notificationEvents'

type Project = components['schemas']['Project']
type ActivityPage = components['schemas']['ActivityPage']
type MemberList = components['schemas']['ProjectMemberList']
type WatchPaths = components['schemas']['MemberWatchPathsUpdate']
type RepoWatch = components['schemas']['RepositoryWatch']
type RepoOverview = components['schemas']['RepositoryOverview']

type SettingsTab = 'general' | 'scope' | 'advanced' | 'danger'

const MAX_WATCH_PATHS = 20

function arraysEqual(a: string[], b: string[]): boolean {
  if (a.length !== b.length) return false
  return a.every((v, idx) => v === b[idx])
}

export function ProjectSettingsView({
  project,
  initialShowActivity = false,
  busy,
  error,
  notice,
  onSaveProject,
  onRequestDelete,
  onRestoreArchived,
  onBackToProject,
  onGoToMembers,
  onDismissNotice,
}: {
  project: Project
  initialShowActivity?: boolean
  busy: boolean
  error: string
  notice: string
  onSaveProject: (payload: { title: string; description: string; repository_url?: string }) => Promise<void>
  onRequestDelete: () => void
  onRestoreArchived: () => Promise<void>
  onBackToProject: () => void
  onGoToMembers: () => void
  onDismissNotice: () => void
}) {
  const { state } = useAuth()
  const me = state.kind === 'user' ? state.user : null
  const sync = useRepositorySync()

  const [tab, setTab] = useState<SettingsTab>('general')
  const [title, setTitle] = useState(project.title)
  const [description, setDescription] = useState(project.description)
  const [url, setUrl] = useState(project.repository_url)

  // Scope & Alerts (real watch paths + real assistant watch automatic toggle)
  const [initialWatchPaths, setInitialWatchPaths] = useState<string[]>([])
  const [watchPaths, setWatchPaths] = useState<string[]>([])
  const [newDir, setNewDir] = useState('')
  const [repoWatch, setRepoWatch] = useState<RepoWatch | null>(null)
  const [watchBranch, setWatchBranch] = useState('')
  const [initialAutoTrack, setInitialAutoTrack] = useState(false)
  const [autoTrack, setAutoTrack] = useState(false)
  const [scopeBusy, setScopeBusy] = useState(false)
  const [localError, setLocalError] = useState('')
  const [localNotice, setLocalNotice] = useState('')

  // Activity modal
  const [activityOpen, setActivityOpen] = useState(initialShowActivity)
  const [activity, setActivity] = useState<ActivityPage | null>(null)
  const [activityBusy, setActivityBusy] = useState(false)

  // AST Reindex feedback
  const [reindexing, setReindexing] = useState(false)
  const [reindexDone, setReindexDone] = useState(false)

  // Sync form fields when project updates from server
  const prevVersionRef = useRef(project.version)
  useEffect(() => {
    if (prevVersionRef.current !== project.version) {
      prevVersionRef.current = project.version
      setTitle(project.title)
      setDescription(project.description)
      setUrl(project.repository_url)
    }
  }, [project.version, project.title, project.description, project.repository_url])

  // Load real watch paths & automatic tracking status
  useEffect(() => {
    let live = true
    const base = `/projects/${project.id}/assistant`
    void Promise.all([
      productRequest<MemberList>(`/projects/${project.id}/members`).catch(() => null),
      productRequest<RepoWatch | null>(`${base}/watch`).catch(() => null),
      productRequest<RepoOverview>(`/projects/${project.id}/repository`).catch(() => null),
    ]).then(([memberList, watchData, repoData]) => {
      if (!live) return
      if (memberList) {
        const mine = memberList.items.find(m => m.user_id === me?.id)
        const paths = mine?.watch_paths ?? []
        setInitialWatchPaths(paths)
        setWatchPaths(paths)
      }
      if (watchData) {
        setRepoWatch(watchData)
        setInitialAutoTrack(Boolean(watchData.automatic))
        setAutoTrack(Boolean(watchData.automatic))
        setWatchBranch(watchData.branch)
      } else if (repoData) {
        setWatchBranch(repoData.default_branch)
      }
    })
    return () => { live = false }
  }, [project.id, me?.id])

  // Load real activity log when modal opens
  useEffect(() => {
    if (!activityOpen) return
    let live = true
    productRequest<ActivityPage>(`/projects/${project.id}/activity`)
      .then(page => { if (live) setActivity(page) })
      .catch(cause => { if (live) setLocalError(cause instanceof Error ? cause.message : 'Chưa tải được lịch sử hoạt động.') })
    return () => { live = false }
  }, [activityOpen, project.id])

  // Escape closes Activity modal
  useEffect(() => {
    if (!activityOpen) return
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setActivityOpen(false)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [activityOpen])

  const generalDirty = useMemo(
    () =>
      title.trim() !== project.title ||
      description !== project.description ||
      (!project.repository_locked && url.trim() !== project.repository_url),
    [title, description, url, project.title, project.description, project.repository_url, project.repository_locked],
  )

  const scopeDirty = useMemo(
    () => !arraysEqual(watchPaths, initialWatchPaths) || autoTrack !== initialAutoTrack,
    [watchPaths, initialWatchPaths, autoTrack, initialAutoTrack],
  )

  const isDirty = generalDirty || scopeDirty
  const anyBusy = busy || scopeBusy
  const repoSlug = project.repository_url.replace(/^https?:\/\/github\.com\//i, '')

  function addWatchedDir() {
    const cleaned = newDir.trim().replace(/\\/g, '/').replace(/^\.\//, '').replace(/\/+$/, '')
    if (!cleaned) return
    if (watchPaths.includes(cleaned)) {
      setNewDir('')
      return
    }
    if (watchPaths.length >= MAX_WATCH_PATHS) {
      setLocalError(`Tối đa ${MAX_WATCH_PATHS} đường dẫn theo dõi cho mỗi dự án.`)
      return
    }
    setWatchPaths(prev => [...prev, cleaned])
    setNewDir('')
    setLocalError('')
  }

  function removeWatchedDir(path: string) {
    setWatchPaths(prev => prev.filter(item => item !== path))
  }

  function discardAll() {
    setTitle(project.title)
    setDescription(project.description)
    setUrl(project.repository_url)
    setWatchPaths(initialWatchPaths)
    setAutoTrack(initialAutoTrack)
    setLocalError('')
    setLocalNotice('')
  }

  async function saveAll() {
    if (anyBusy) return
    setLocalError('')
    setLocalNotice('')
    const trimmedTitle = title.trim()
    if (!trimmedTitle) {
      setLocalError('Tên dự án không được để trống.')
      return
    }

    if (generalDirty) {
      await onSaveProject({
        title: trimmedTitle,
        description,
        ...(!project.repository_locked && url.trim() !== project.repository_url ? { repository_url: url.trim() } : {}),
      })
    }

    if (scopeDirty) {
      setScopeBusy(true)
      try {
        if (!arraysEqual(watchPaths, initialWatchPaths)) {
          const saved = await productRequest<WatchPaths>(
            `/projects/${project.id}/members/me/watch-paths`,
            'PUT',
            { paths: watchPaths },
          )
          const next = saved.paths ?? []
          setInitialWatchPaths(next)
          setWatchPaths(next)
          notifyRefresh()
        }
        if (autoTrack !== initialAutoTrack && watchBranch) {
          const updatedWatch = await productRequest<RepoWatch>(
            `/projects/${project.id}/assistant/watch`,
            'PUT',
            {
              branch: watchBranch,
              paths: repoWatch?.paths ?? watchPaths,
              automatic: autoTrack,
              interval_seconds: repoWatch?.interval_seconds ?? 600,
              version: repoWatch?.version ?? 0,
            },
          )
          setRepoWatch(updatedWatch)
          setInitialAutoTrack(Boolean(updatedWatch.automatic))
          setAutoTrack(Boolean(updatedWatch.automatic))
        }
        if (!generalDirty) {
          setLocalNotice('Đã lưu cấu hình phạm vi & cảnh báo.')
        }
      } catch (cause) {
        setLocalError(cause instanceof Error ? cause.message : 'Chưa lưu được cấu hình phạm vi theo dõi.')
      } finally {
        setScopeBusy(false)
      }
    }
  }

  async function triggerReindex() {
    if (!sync || reindexing || project.archived) return
    setReindexing(true)
    setReindexDone(false)
    setLocalError('')
    setLocalNotice('')
    try {
      await sync.check()
      await sync.readLatest(true)
      setReindexDone(true)
      setLocalNotice('Đã kích hoạt đồng bộ lại chỉ mục AST và kiểm tra commit mới từ GitHub.')
      window.setTimeout(() => setReindexDone(false), 2000)
    } catch (cause) {
      setLocalError(cause instanceof Error ? cause.message : 'Chưa đồng bộ lại được chỉ mục AST.')
    } finally {
      setReindexing(false)
    }
  }

  async function loadMoreActivity() {
    if (!activity?.next_cursor || activityBusy) return
    setActivityBusy(true)
    try {
      const page = await productRequest<ActivityPage>(
        `/projects/${project.id}/activity?cursor=${encodeURIComponent(activity.next_cursor)}`,
      )
      setActivity(prev => (prev ? { items: [...prev.items, ...page.items], next_cursor: page.next_cursor } : page))
    } catch (cause) {
      setLocalError(cause instanceof Error ? cause.message : 'Chưa tải thêm được lịch sử hoạt động.')
    } finally {
      setActivityBusy(false)
    }
  }

  const navItems: Array<{ id: SettingsTab; label: string; danger?: boolean }> = [
    { id: 'general', label: 'Thông tin chung' },
    { id: 'scope', label: 'Phạm vi & Cảnh báo' },
    { id: 'advanced', label: 'Công cụ nâng cao' },
    { id: 'danger', label: 'Vùng nguy hiểm', danger: true },
  ]

  return (
    <div className="sr-set-shell">
      {/* Header Row */}
      <div className="sr-set-header">
        <div className="sr-set-header-id">
          <h1>Cài đặt — {project.title}</h1>
          <p className="sr-set-slug">{repoSlug}</p>
        </div>

        <div className="sr-set-header-actions">
          <button type="button" className="sr-ui-btn" onClick={() => setActivityOpen(true)}>
            Xem hoạt động
          </button>
          <button type="button" className="sr-ui-btn" onClick={onBackToProject}>
            ← Quay lại dự án
          </button>
        </div>
      </div>

      {(error || localError) && <FormNotice error>{error || localError}</FormNotice>}
      {(notice || localNotice) && (
        <div className="sr-set-notice-row">
          <FormNotice>{notice || localNotice}</FormNotice>
          <button
            type="button"
            className="sr-ui-icon-btn"
            aria-label="Đóng thông báo"
            onClick={() => {
              onDismissNotice()
              setLocalNotice('')
            }}
          >
            ×
          </button>
        </div>
      )}

      {/* 2-Column Body */}
      <div className="sr-set-layout">
        <nav className="sr-set-subnav" aria-label="Mục cài đặt dự án">
          {navItems.map(item => (
            <button
              key={item.id}
              type="button"
              className={`sr-set-tab${tab === item.id ? ' is-active' : ''}${item.danger ? ' is-danger' : ''}`}
              aria-current={tab === item.id ? 'page' : undefined}
              onClick={() => setTab(item.id)}
            >
              {item.label}
            </button>
          ))}
        </nav>

        <div className="sr-set-content">
          {tab === 'general' && (
            <section className="sr-set-card" aria-label="Thông tin chung">
              <div className="sr-set-card-head">
                <h2>Thông tin chung</h2>
                <p>Tên hiển thị và kho lưu trữ liên kết của dự án.</p>
              </div>
              <div className="sr-set-card-body">
                <div className="sr-set-field">
                  <label htmlFor="edit-title">Tên dự án</label>
                  <input
                    id="edit-title"
                    type="text"
                    value={title}
                    onChange={e => setTitle(e.target.value)}
                    maxLength={120}
                    disabled={anyBusy}
                  />
                </div>

                <div className="sr-set-field">
                  <label htmlFor="edit-repository">URL repo GitHub public</label>
                  <div className="sr-set-lock-wrap">
                    <input
                      id="edit-repository"
                      type="url"
                      className={project.repository_locked ? 'is-locked' : ''}
                      value={url}
                      onChange={e => setUrl(e.target.value)}
                      maxLength={240}
                      readOnly={Boolean(project.repository_locked)}
                      disabled={anyBusy}
                      aria-describedby="edit-repository-hint"
                    />
                    {project.repository_locked && (
                      <span className="sr-set-lock-icon" title="Đã khóa theo lịch sử phân tích" aria-hidden="true">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                          <rect x="3" y="11" width="18" height="11" rx="2" ry="2" />
                          <path d="M7 11V7a5 5 0 0 1 10 0v4" />
                        </svg>
                      </span>
                    )}
                  </div>
                  <p id="edit-repository-hint" className="sr-set-hint">
                    {project.repository_locked
                      ? 'Repo đã cố định theo lịch sử phân tích.'
                      : 'Bạn có thể đổi đường dẫn GitHub trước khi dự án có dữ liệu phân tích.'}{' '}
                    <Link to="/app/projects?create=1" className="sr-set-link">
                      Tạo dự án mới
                    </Link>
                  </p>
                </div>

                <div className="sr-set-field">
                  <label htmlFor="edit-description">
                    Mô tả dự án <span className="sr-set-opt">(tùy chọn)</span>
                  </label>
                  <textarea
                    id="edit-description"
                    rows={3}
                    value={description}
                    onChange={e => setDescription(e.target.value)}
                    placeholder="Ghi chú ngắn về kiến trúc hoặc phạm vi dịch vụ..."
                    maxLength={500}
                    disabled={anyBusy}
                  />
                </div>
              </div>
            </section>
          )}

          {tab === 'scope' && (
            <section className="sr-set-card" aria-label="Phạm vi và cảnh báo">
              <div className="sr-set-card-head">
                <h2>Phạm vi &amp; Cảnh báo</h2>
                <p>Chọn thư mục bạn phụ trách để nhận cảnh báo khi có commit chạm vùng.</p>
              </div>
              <div className="sr-set-card-body">
                <div className="sr-set-field">
                  <div className="sr-set-field-row-head">
                    <label htmlFor="set-new-dir">Thư mục đang theo dõi ({watchPaths.length}/{MAX_WATCH_PATHS})</label>
                    <button type="button" className="sr-set-text-btn" onClick={onGoToMembers}>
                      Chọn từ cây thư mục →
                    </button>
                  </div>

                  <div className="sr-set-tags">
                    {watchPaths.length > 0 ? (
                      watchPaths.map(dir => (
                        <span className="sr-set-tag" key={dir}>
                          <code>{dir}</code>
                          <button
                            type="button"
                            aria-label={`Bỏ theo dõi ${dir}`}
                            disabled={anyBusy}
                            onClick={() => removeWatchedDir(dir)}
                          >
                            ×
                          </button>
                        </span>
                      ))
                    ) : (
                      <span className="sr-set-hint">Chưa có thư mục nào được cấu hình.</span>
                    )}
                  </div>

                  <div className="sr-set-inline-add">
                    <input
                      id="set-new-dir"
                      type="text"
                      value={newDir}
                      onChange={e => setNewDir(e.target.value)}
                      onKeyDown={e => {
                        if (e.key === 'Enter') {
                          e.preventDefault()
                          addWatchedDir()
                        }
                      }}
                      placeholder="vd: src/services hoặc auth-service"
                      disabled={anyBusy}
                    />
                    <button type="button" className="sr-ui-btn" disabled={anyBusy || !newDir.trim()} onClick={addWatchedDir}>
                      Thêm
                    </button>
                  </div>
                </div>

                <div className="sr-set-divider" />

                <div className="sr-set-switch-row">
                  <div>
                    <div className="sr-set-row-title">Tự động kiểm tra thay đổi định kỳ</div>
                    <div className="sr-set-row-sub">
                      Theo dõi nhánh mặc định ({watchBranch || 'chưa đồng bộ'}) và ghi nhận thông báo khi phần mã đang theo dõi thay đổi.
                    </div>
                  </div>
                  <button
                    type="button"
                    role="switch"
                    aria-checked={autoTrack}
                    aria-label="Tự động kiểm tra thay đổi định kỳ"
                    disabled={anyBusy || project.archived || !watchBranch}
                    className={`sr-toggle${autoTrack ? ' is-on' : ''}`}
                    onClick={() => setAutoTrack(prev => !prev)}
                  >
                    <span className="sr-toggle-thumb" />
                  </button>
                </div>
              </div>
            </section>
          )}

          {tab === 'advanced' && (
            <section className="sr-set-card" aria-label="Công cụ nâng cao">
              <div className="sr-set-card-head">
                <h2>Công cụ nâng cao</h2>
                <p>Mô phỏng thay đổi trước khi sửa mã nguồn và đồng bộ lại chỉ mục AST.</p>
              </div>
              <div className="sr-set-card-body">
                <div className="sr-set-feature-box">
                  <div>
                    <div className="sr-set-row-title">Thử thay đổi &amp; So sánh phương án (What-If)</div>
                    <div className="sr-set-row-sub">
                      Chạy phân tích tĩnh AST trước để xem cây phụ thuộc và dự đoán vùng ảnh hưởng trước khi tạo PR.
                    </div>
                  </div>
                  <Link to={`/app/projects/${project.id}/what-if`} className="sr-ui-btn">
                    Mở công cụ →
                  </Link>
                </div>

                <div className="sr-set-divider" />

                <div className="sr-set-switch-row">
                  <div>
                    <div className="sr-set-row-title">Đồng bộ lại chỉ mục AST</div>
                    <div className="sr-set-row-sub">
                      Kiểm tra commit mới từ GitHub và quét lại đồ thị kiến trúc nếu sơ đồ dịch vụ bị lệch.
                    </div>
                  </div>
                  <button
                    type="button"
                    className="sr-ui-btn"
                    disabled={reindexing || project.archived || !sync}
                    onClick={() => void triggerReindex()}
                  >
                    <svg
                      className={`sr-spin-icon${reindexing ? ' is-spinning' : ''}`}
                      width="14"
                      height="14"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="2"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    >
                      <path d="M21 12a9 9 0 1 1-9-9c2.52 0 4.93 1 6.74 2.74L21 8" />
                      <path d="M21 3v5h-5" />
                    </svg>
                    <span>{reindexing ? 'Đang đồng bộ…' : reindexDone ? 'Đã đồng bộ' : 'Đồng bộ lại'}</span>
                  </button>
                </div>
              </div>
            </section>
          )}

          {tab === 'danger' && (
            <section className="sr-set-card is-danger" aria-label="Vùng nguy hiểm">
              <div className="sr-set-card-head is-danger">
                <h2>Vùng nguy hiểm</h2>
                <p>Các thao tác ảnh hưởng trực tiếp tới trạng thái hoạt động của dự án.</p>
              </div>
              <div className="sr-set-card-body">
                {project.archived && (
                  <>
                    <div className="sr-set-switch-row">
                      <div>
                        <div className="sr-set-row-title">Khôi phục dự án đang lưu trữ</div>
                        <div className="sr-set-row-sub">
                          Bật lại quyền phân tích và đồng bộ commit cho dự án này.
                        </div>
                      </div>
                      <button
                        type="button"
                        className="sr-ui-btn is-primary"
                        disabled={anyBusy}
                        onClick={() => void onRestoreArchived()}
                      >
                        Khôi phục hoạt động
                      </button>
                    </div>
                    <div className="sr-set-divider" />
                  </>
                )}

                <div className="sr-set-switch-row">
                  <div>
                    <div className="sr-set-row-title">Đưa dự án vào thùng rác</div>
                    <div className="sr-set-row-sub">
                      Dự án sẽ tạm dừng quét AST và chuyển vào Thùng rác. Bạn vẫn có thể khôi phục lại bất cứ lúc nào.
                    </div>
                  </div>
                  <button
                    type="button"
                    className="sr-ui-btn is-danger"
                    disabled={anyBusy}
                    onClick={onRequestDelete}
                  >
                    Đưa vào thùng rác
                  </button>
                </div>
              </div>
            </section>
          )}
        </div>
      </div>

      {/* Floating Unsaved Changes Bar */}
      <div className={`sr-save-bar${isDirty ? ' is-visible' : ''}`} role="status" aria-live="polite">
        <div className="sr-save-bar-label">
          <span className="sr-save-dot" aria-hidden="true" />
          <span>Bạn có thay đổi chưa lưu</span>
        </div>
        <div className="sr-save-bar-actions">
          <button type="button" className="sr-ui-btn is-ghost" disabled={anyBusy} onClick={discardAll}>
            Hủy
          </button>
          <button type="button" className="sr-ui-btn is-primary" disabled={anyBusy} onClick={() => void saveAll()}>
            {anyBusy ? 'Đang lưu…' : 'Lưu thay đổi'}
          </button>
        </div>
      </div>

      {/* Recent Activity Modal */}
      {activityOpen && (
        <div className="sr-modal-backdrop" role="presentation" onClick={() => setActivityOpen(false)}>
          <div
            className="sr-modal-box is-wide"
            role="dialog"
            aria-modal="true"
            aria-labelledby="sr-activity-title"
            onClick={e => e.stopPropagation()}
          >
            <div className="sr-modal-head">
              <div>
                <h3 id="sr-activity-title">Hoạt động gần đây</h3>
                <p className="sr-modal-sub">{repoSlug}</p>
              </div>
              <button type="button" className="sr-ui-icon-btn" aria-label="Đóng" onClick={() => setActivityOpen(false)}>
                ×
              </button>
            </div>
            <div className="sr-activity-list">
              {!activity && !localError && <p className="sr-modal-empty">Đang tải hoạt động…</p>}
              {activity && activity.items.length === 0 && (
                <p className="sr-modal-empty">Chưa có hoạt động nào được ghi nhận cho dự án này.</p>
              )}
              {activity?.items.map(item => (
                <div className="sr-activity-row" key={item.id}>
                  <span className="sr-activity-action">{activityLabel(item.action)}</span>
                  <time dateTime={item.created_at}>
                    {new Date(item.created_at).toLocaleString('vi-VN')}
                  </time>
                </div>
              ))}
              {activity?.next_cursor && (
                <div className="sr-activity-more">
                  <button type="button" className="sr-ui-btn" disabled={activityBusy} onClick={() => void loadMoreActivity()}>
                    {activityBusy ? 'Đang tải…' : 'Tải thêm hoạt động'}
                  </button>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
