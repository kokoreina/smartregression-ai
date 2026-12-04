import { actionLabel, statusLabel } from '../../content/presentation'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import type { components } from '../../types/generated'
import { productDownload, productRequest } from '../auth/authClient'
import { FormNotice } from '../auth/AuthViews'
import { WorkspaceIcon } from '../../components/WorkspaceIcon'
import { DashboardCharts } from './DashboardCharts'
import { notifyRefresh } from './notificationEvents'
import './dashboard.css'

type Summary = components['schemas']['Dashboard']
type Page = components['schemas']['RunPage']
type Projects = components['schemas']['ProjectPage']
type Usage = components['schemas']['UsagePage']
type NotificationPage = components['schemas']['CommitNotificationPage']
type NotificationItem = components['schemas']['CommitNotificationItem']
type UnreadCount = components['schemas']['UnreadCountView']

function RunTable({ items }: { items: Page['items'] }) {
  return (
    <div className="table-scroll">
      <table>
        <thead>
          <tr><th>Run</th><th>Commit</th><th>Tĩnh / AI</th><th>Bắt đầu</th></tr>
        </thead>
        <tbody>
          {items.map(run => (
            <tr key={run.id}>
              <td><Link to={`/app/projects/${run.project_id}/runs/${run.id}`}>{run.id.slice(0, 12)}</Link></td>
              <td>{run.base.slice(0, 8)} → {run.target.slice(0, 8)}</td>
              <td>{run.status} / {run.ai_status}</td>
              <td>{new Date(run.started_at).toLocaleString('vi-VN')}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function download(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a'); anchor.href = url; anchor.download = filename; anchor.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

function impactAlertHref(item: NotificationItem): string {
  const qs = new URLSearchParams({
    section: 'explorer',
    mode: 'dependencies',
    commit: item.target_commit,
  })
  if (item.base_commit) qs.set('base', item.base_commit)
  if (item.touches_my_scope) qs.set('scope_mode', 'mine')
  return `/app/projects/${item.project_id}?${qs.toString()}`
}

function extractCommitBadge(item: NotificationItem): string {
  const msg = item.commits[0]?.message ?? ''
  const prMatch = msg.match(/#(\d+)/)
  if (prMatch) return `PR #${prMatch[1]}`
  return item.target_commit.slice(0, 7)
}

function formatRelativeTime(iso: string | undefined, nowMs: number): string {
  if (!iso) return ''
  const ts = Date.parse(iso)
  if (Number.isNaN(ts)) return ''
  const diffSec = Math.max(0, Math.floor((nowMs - ts) / 1000))
  if (diffSec < 60) return 'vừa xong'
  const diffMin = Math.floor(diffSec / 60)
  if (diffMin < 60) return `${diffMin} phút trước`
  const diffHour = Math.floor(diffMin / 60)
  if (diffHour < 24) return `${diffHour} giờ trước`
  const diffDay = Math.floor(diffHour / 24)
  if (diffDay === 1) return 'hôm qua'
  if (diffDay < 30) return `${diffDay} ngày trước`
  return new Date(ts).toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit' })
}

function formatAlertStamp(iso: string, nowMs: number): string {
  const ts = Date.parse(iso)
  if (Number.isNaN(ts)) return ''
  const d = new Date(ts)
  const sameDay = nowMs - ts < 86400000 && d.getDate() === new Date(nowMs).getDate()
  if (sameDay) {
    return d.toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' }) + ' ' +
      d.toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit' })
  }
  return d.toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit' })
}

export function Dashboard() {
  const [params, setParams] = useSearchParams()
  const viewId = params.get('view') ?? ''
  const [leftTab, setLeftTab] = useState<'projects' | 'analytics'>(() => (viewId ? 'analytics' : 'projects'))
  const [projectFilter, setProjectFilter] = useState<'all' | 'alerts' | 'stable'>('all')
  const [alertTab, setAlertTab] = useState<'mine' | 'all'>('all')
  const [search, setSearch] = useState('')
  const [summary, setSummary] = useState<Summary | null>(null)
  const [rows, setRows] = useState<Page | null>(null)
  const [projects, setProjects] = useState<Projects['items']>([])
  const [projectsStatus, setProjectsStatus] = useState<'loading' | 'ready' | 'unavailable'>('loading')
  const [notifications, setNotifications] = useState<NotificationItem[]>([])
  const [unreadCounts, setUnreadCounts] = useState<UnreadCount | null>(null)
  const [syncingCommits, setSyncingCommits] = useState(false)
  const [markingId, setMarkingId] = useState('')
  const [project, setProject] = useState('')
  const [days, setDays] = useState('30')
  const [status, setStatus] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [offset, setOffset] = useState(0)
  const [usage, setUsage] = useState<Usage | null>(null)
  const [usageOffset, setUsageOffset] = useState(0)
  const [nowMs, setNowMs] = useState(() => Date.now())
  const flight = useRef(false)
  const searchInputRef = useRef<HTMLInputElement | null>(null)
  const initialAlertTabChosen = useRef(false)

  useEffect(() => {
    const timer = window.setInterval(() => setNowMs(Date.now()), 60000)
    return () => window.clearInterval(timer)
  }, [])

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        setLeftTab('projects')
        searchInputRef.current?.focus()
        searchInputRef.current?.select()
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [])

  useEffect(() => {
    let active = true
    Promise.all([
      productRequest<Projects>('/projects?archived=false&limit=100'),
      productRequest<Projects>('/projects?archived=true&limit=100'),
    ])
      .then(values => {
        if (active) {
          setProjects(values.flatMap(value => value.items))
          setProjectsStatus('ready')
        }
      })
      .catch(() => { if (active) setProjectsStatus('unavailable') })
    return () => { active = false }
  }, [])

  const loadNotifications = useCallback(async () => {
    const [notifPage, counts]: [NotificationPage | null, UnreadCount | null] = await Promise.all([
      fetch('/api/v1/notifications?limit=40', { credentials: 'same-origin', cache: 'no-store' })
        .then(res => (res.ok ? res.json() : null))
        .catch(() => null),
      fetch('/api/v1/notifications/unread-count', { credentials: 'same-origin', cache: 'no-store' })
        .then(res => (res.ok ? res.json() : null))
        .catch(() => null),
    ])
    if (notifPage && Array.isArray(notifPage.items)) {
      setNotifications(notifPage.items)
      if (!initialAlertTabChosen.current) {
        initialAlertTabChosen.current = true
        if (notifPage.items.some(item => item.touches_my_scope)) {
          setAlertTab('mine')
        }
      }
    }
    if (counts && typeof counts.total_badge === 'number') setUnreadCounts(counts)
  }, [])

  useEffect(() => {
    let active = true
    const run = () => {
      if (!active) return
      void loadNotifications()
    }
    run()
    const timer = window.setInterval(() => {
      if (!document.hidden) run()
    }, 15000)
    const onVisible = () => {
      if (!document.hidden) run()
    }
    window.addEventListener('focus', run)
    document.addEventListener('visibilitychange', onVisible)
    window.addEventListener('sr:notifications-refresh', run)
    return () => {
      active = false
      window.clearInterval(timer)
      window.removeEventListener('focus', run)
      document.removeEventListener('visibilitychange', onVisible)
      window.removeEventListener('sr:notifications-refresh', run)
    }
  }, [loadNotifications])

  const activeProjectIdsKey = projects
    .filter(item => !item.archived)
    .slice(0, 6)
    .map(item => item.id)
    .join(',')

  const syncCommitsNow = useCallback(async (ids: string[]) => {
    if (!ids.length) return
    for (const id of ids) {
      try {
        await productRequest(`/projects/${id}/repository-sync/check`, 'POST', {})
      } catch {
        // Respect cooldown / rate-limit silently
      }
      try {
        await productRequest(`/projects/${id}/notifications/sync-latest`, 'POST', {})
      } catch {
        // Ignore projects without cached overview yet
      }
    }
    await loadNotifications()
    notifyRefresh()
  }, [loadNotifications])

  async function handleManualSyncCommits() {
    if (syncingCommits || !activeProjectIdsKey) return
    setSyncingCommits(true)
    try {
      await syncCommitsNow(activeProjectIdsKey.split(',').filter(Boolean))
    } finally {
      setSyncingCommits(false)
    }
  }

  async function markNotificationRead(id: string) {
    if (markingId) return
    setMarkingId(id)
    try {
      await productRequest(`/notifications/${id}/read`, 'POST', {})
      const nowIso = new Date().toISOString()
      setNotifications(prev => prev.map(item => (item.id === id ? { ...item, read_at: item.read_at ?? nowIso } : item)))
      notifyRefresh()
    } catch {
      // Non-fatal
    } finally {
      setMarkingId('')
    }
  }

  useEffect(() => {
    if (!viewId) return
    let active = true
    Promise.all([
      productRequest<Summary>(`/reporting/views/${viewId}`),
      productRequest<Page>(`/reporting/views/${viewId}/runs?offset=${offset}`),
    ])
      .then(([value, page]) => { if (active) { setSummary(value); setRows(page) } })
      .catch(cause => { if (active) setError(cause instanceof Error ? cause.message : 'Chưa đọc được tổng quan.') })
    return () => { active = false }
  }, [viewId, offset])

  useEffect(() => {
    if (!viewId) return
    let active = true
    productRequest<Usage>(`/reporting/views/${viewId}/usage?offset=${usageOffset}`)
      .then(value => { if (active) setUsage(value) })
      .catch(cause => { if (active) setError(cause instanceof Error ? cause.message : 'Chưa đọc được usage.') })
    return () => { active = false }
  }, [viewId, usageOffset])

  async function apply(event?: React.FormEvent) {
    event?.preventDefault()
    if (flight.current) return
    flight.current = true; setBusy(true); setError('')
    try {
      const value = await productRequest<Summary>('/reporting/views', 'POST', {
        project_id: project || null, status: status || null,
        start: new Date(Date.now() - Number(days) * 86400000).toISOString(),
        timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
      })
      setSummary(value); setRows(null); setOffset(0); setUsageOffset(0)
      setLeftTab('analytics')
      setParams({ view: value.snapshot_id })
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Chưa tạo được tổng quan.') }
    finally { flight.current = false; setBusy(false) }
  }

  async function csv() {
    if (!summary || flight.current) return
    flight.current = true; setBusy(true); setError('')
    try { download(await productDownload(`/reporting/views/${summary.snapshot_id}/csv`), 'smartregression-runs.csv') }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Chưa xuất được CSV.') }
    finally { flight.current = false; setBusy(false) }
  }

  const current = summary?.snapshot_id === viewId ? summary : null
  const activeProjects = useMemo(() => projects.filter(item => !item.archived), [projects])
  const myAlerts = useMemo(() => notifications.filter(item => item.touches_my_scope), [notifications])
  const focusUnread = unreadCounts?.focus_unread ?? myAlerts.filter(item => !item.read_at).length

  const projectAlertMeta = useMemo(() => {
    const map = new Map<string, { focusCount: number; unreadCount: number; latestActivity: string }>()
    for (const item of notifications) {
      const entry = map.get(item.project_id) ?? { focusCount: 0, unreadCount: 0, latestActivity: '' }
      if (!item.read_at) {
        entry.unreadCount += 1
        if (item.touches_my_scope) entry.focusCount += 1
      }
      const stamp = item.commits[0]?.date || item.created_at
      if (stamp && (!entry.latestActivity || stamp > entry.latestActivity)) {
        entry.latestActivity = stamp
      }
      map.set(item.project_id, entry)
    }
    return map
  }, [notifications])

  const filteredProjects = useMemo(() => {
    const q = search.trim().toLowerCase()
    const list = activeProjects.filter(item => {
      if (q) {
        const slug = item.repository_url.replace('https://github.com/', '').toLowerCase()
        if (!item.title.toLowerCase().includes(q) && !slug.includes(q)) return false
      }
      const meta = projectAlertMeta.get(item.id)
      const hasAlert = (meta?.focusCount ?? 0) > 0
      if (projectFilter === 'alerts') return hasAlert
      if (projectFilter === 'stable') return !hasAlert
      return true
    })
    return [...list].sort((a, b) => {
      const aMeta = projectAlertMeta.get(a.id)
      const bMeta = projectAlertMeta.get(b.id)
      const aFocus = aMeta?.focusCount ?? 0
      const bFocus = bMeta?.focusCount ?? 0
      if (aFocus !== bFocus) return bFocus - aFocus
      const aStamp = aMeta?.latestActivity || a.updated_at
      const bStamp = bMeta?.latestActivity || b.updated_at
      return bStamp.localeCompare(aStamp)
    })
  }, [activeProjects, search, projectFilter, projectAlertMeta])

  const visibleAlerts = alertTab === 'mine' ? myAlerts : notifications
  const alertProjectCount = useMemo(
    () => activeProjects.filter(p => (projectAlertMeta.get(p.id)?.focusCount ?? 0) > 0).length,
    [activeProjects, projectAlertMeta],
  )

  const filterForm = (
    <form className="dash-analytics-filter-bar" onSubmit={apply} aria-busy={busy}>
      <label>Dự án
        <select value={project} onChange={event => setProject(event.target.value)}>
          <option value="">Tất cả dự án</option>
          {projects.map(item => <option value={item.id} key={item.id}>{item.title}</option>)}
        </select>
      </label>
      <label>Thời gian
        <select value={days} onChange={event => setDays(event.target.value)}>
          <option value="7">7 ngày</option>
          <option value="30">30 ngày</option>
          <option value="90">90 ngày</option>
        </select>
      </label>
      <label>Trạng thái
        <select value={status} onChange={event => setStatus(event.target.value)}>
          <option value="">Tất cả</option>
          {['queued', 'running', 'completed', 'failed', 'interrupted'].map(value => (
            <option key={value} value={value}>{statusLabel(value)}</option>
          ))}
        </select>
      </label>
      <button disabled={busy} className="primary-button">{busy ? 'Đang tải…' : 'Xem thống kê'}</button>
    </form>
  )

  return (
    <section className="dashboard-page dash-v2">
      <div className="dash-topbar">
        <div className="dash-topbar-left">
          <h1>Tổng quan</h1>
          <span className="dash-topbar-sep" aria-hidden="true">·</span>
          <span className="dash-topbar-count">
            {projectsStatus === 'ready' ? `${activeProjects.length} dự án` : 'Đang tải…'}
          </span>
          <span className="dash-topbar-sep" aria-hidden="true">·</span>
          {focusUnread > 0 ? (
            <button
              type="button"
              className="dash-topbar-alert-link"
              onClick={() => { setLeftTab('projects'); setProjectFilter('alerts'); setAlertTab('mine') }}
            >
              {focusUnread} cảnh báo chạm vùng bạn
            </button>
          ) : (
            <span className="dash-topbar-ok">Ổn định</span>
          )}
        </div>

        <div className="dash-topbar-right">
          <div className="dash-search-box">
            <svg className="dash-search-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
              <circle cx="11" cy="11" r="7" />
              <path d="m20 20-3.5-3.5" strokeLinecap="round" />
            </svg>
            <input
              ref={searchInputRef}
              type="text"
              value={search}
              onChange={event => {
                setSearch(event.target.value)
                if (leftTab !== 'projects') setLeftTab('projects')
              }}
              placeholder="Tìm dự án..."
              aria-label="Tìm nhanh dự án"
              maxLength={120}
            />
            {search ? (
              <button type="button" className="dash-search-clear" aria-label="Xóa từ khóa" onClick={() => setSearch('')}>×</button>
            ) : (
              <kbd className="dash-search-kbd" aria-hidden="true">⌘K</kbd>
            )}
          </div>
          <Link className="primary-button dash-create-btn" to="/app/projects?create=1">
            + Tạo dự án
          </Link>
        </div>
      </div>

      {error && <FormNotice error>{error}</FormNotice>}

      <div className="dash-split">
        <section className="dash-panel dash-panel-main" aria-label={leftTab === 'projects' ? 'Danh sách dự án' : 'Thống kê và chi phí'}>
          <div className="dash-panel-toolbar">
            <div className="dash-segmented" role="tablist" aria-label="Chế độ xem tổng quan">
              <button
                type="button"
                role="tab"
                aria-selected={leftTab === 'projects'}
                className={leftTab === 'projects' ? 'is-active' : ''}
                onClick={() => setLeftTab('projects')}
              >
                <span>Dự án</span>
                <span className="dash-seg-count">({activeProjects.length})</span>
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={leftTab === 'analytics'}
                className={leftTab === 'analytics' ? 'is-active' : ''}
                onClick={() => setLeftTab('analytics')}
              >
                <span>Thống kê &amp; Chi phí</span>
              </button>
            </div>

            {leftTab === 'projects' && (
              <div className="dash-filter-pills" role="group" aria-label="Lọc trạng thái dự án">
                {(
                  [
                    ['all', 'Tất cả'],
                    ['alerts', alertProjectCount > 0 ? `Có cảnh báo (${alertProjectCount})` : 'Có cảnh báo'],
                    ['stable', 'Ổn định'],
                  ] as const
                ).map(([id, label]) => (
                  <button
                    key={id}
                    type="button"
                    aria-pressed={projectFilter === id}
                    className={projectFilter === id ? 'is-active' : ''}
                    onClick={() => setProjectFilter(id)}
                  >
                    {label}
                  </button>
                ))}
              </div>
            )}
          </div>

          {leftTab === 'projects' ? (
            <div className="dash-project-list-wrap">
              {projectsStatus === 'loading' ? (
                <p className="dash-empty-state" role="status">Đang tải danh sách dự án…</p>
              ) : projectsStatus === 'unavailable' ? (
                <div className="dash-empty-state">
                  <p>Chưa đọc được danh sách dự án.</p>
                  <Link className="secondary-action" to="/app/projects">Mở trang dự án để thử lại</Link>
                </div>
              ) : filteredProjects.length === 0 ? (
                <div className="dash-empty-state">
                  <WorkspaceIcon name="projects" />
                  <p>
                    {search.trim()
                      ? `Không tìm thấy dự án khớp “${search.trim()}”.`
                      : projectFilter === 'alerts'
                        ? 'Tuyệt vời — hiện không có dự án nào chạm vùng cảnh báo của bạn.'
                        : 'Chưa có dự án đang hoạt động.'}
                  </p>
                  {activeProjects.length === 0 && (
                    <Link className="primary-button" to="/app/projects?create=1">+ Tạo dự án đầu tiên</Link>
                  )}
                </div>
              ) : (
                <ul className="dash-v2-rows">
                  {filteredProjects.map(item => {
                    const slug = item.repository_url.replace('https://github.com/', '')
                    const meta = projectAlertMeta.get(item.id)
                    const focusCount = meta?.focusCount ?? 0
                    const unreadCount = meta?.unreadCount ?? 0
                    const lastStamp = meta?.latestActivity || item.updated_at
                    return (
                      <li key={item.id} className="dash-v2-row">
                        <Link className="dash-v2-row-link" to={`/app/projects/${item.id}`}>
                          <span className="dash-v2-folder" aria-hidden="true">
                            <WorkspaceIcon name="projects" />
                          </span>
                          <span className="dash-v2-row-id">
                            <strong>{item.title}</strong>
                            <small>{slug}</small>
                          </span>
                        </Link>
                        <div className="dash-v2-row-actions">
                          <div className="dash-v2-quick-links" aria-label={`Lối tắt ${item.title}`}>
                            <Link to={`/app/projects/${item.id}?section=explorer&mode=architecture`}>Kiến trúc</Link>
                            <Link to={`/app/projects/${item.id}?section=explorer&mode=dependencies`}>Ảnh hưởng</Link>
                            <Link to={`/app/projects/${item.id}?section=updates`}>Nhật ký</Link>
                          </div>
                          <span className={`dash-v2-status${focusCount > 0 ? ' is-warn' : unreadCount > 0 ? ' is-info' : ''}`}>
                            <span className="dash-v2-dot" aria-hidden="true" />
                            {focusCount > 0
                              ? `${focusCount} chạm vùng`
                              : unreadCount > 0
                                ? `${unreadCount} mới`
                                : 'Ổn định'}
                          </span>
                          <time className="dash-v2-time" dateTime={lastStamp} title={new Date(lastStamp).toLocaleString('vi-VN')}>
                            {formatRelativeTime(lastStamp, nowMs)}
                          </time>
                        </div>
                      </li>
                    )
                  })}
                </ul>
              )}
            </div>
          ) : (
            <div className="dash-analytics-panel">
              {filterForm}
              {!current ? (
                <div className="dash-empty-state">
                  <WorkspaceIcon name="overview" />
                  <p>Chọn bộ lọc và bấm <strong>Xem thống kê</strong> để tải biểu đồ lượt phân tích, chi phí thực tế và xuất CSV.</p>
                </div>
              ) : (
                <div className="dash-analytics-results">
                  <div className="report-provenance dash-provenance-compact">
                    <small>
                      Chốt lúc {new Date(current.filters.as_of).toLocaleString('vi-VN')} · múi giờ {current.filters.timezone}
                    </small>
                    <button type="button" className="secondary-action" disabled={busy || current.total_runs > 10000} onClick={() => void csv()}>
                      Xuất CSV
                    </button>
                  </div>

                  <div className="dashboard-kpis">
                    {[
                      ['Lượt phân tích', current.total_runs],
                      ['Dự án có run', current.project_count],
                      ['Chi phí đã biết (USD)', current.known_actual_micro_usd == null ? 'N/A' : (current.known_actual_micro_usd / 1e6).toFixed(6)],
                      ['Chưa biết chi phí', current.unknown_actual_count],
                    ].map(([label, value]) => (
                      <a href={label === 'Lượt phân tích' || label === 'Dự án có run' ? '#dashboard-runs' : '#dashboard-usage'} className="auth-card" key={label}>
                        <span>{label}</span>
                        <strong>{value}</strong>
                        <small>Xem chi tiết ↓</small>
                      </a>
                    ))}
                  </div>

                  <p className="dash-reservation-note">
                    Khoản giữ chỗ chưa quyết toán: {(current.reservation_micro_usd / 1e6).toFixed(6)} USD (không phải chi phí thực tế).
                  </p>

                  <DashboardCharts summary={current} />

                  <section className="dash-subcard" id="dashboard-runs">
                    <h3>Run trong khoảng thời gian</h3>
                    <div className="screen-only"><RunTable items={rows?.items ?? []} /></div>
                    {rows?.items.length === 0 && <p className="muted">Không có run khớp bộ lọc.</p>}
                    <div className="dialog-actions dashboard-actions">
                      <button type="button" disabled={offset === 0} onClick={() => setOffset(value => Math.max(0, value - 25))}>Trang trước</button>
                      <button type="button" disabled={!rows?.next_cursor} onClick={() => setOffset(value => value + 25)}>Trang tiếp</button>
                    </div>
                  </section>

                  <section id="dashboard-usage" className="dash-subcard">
                    <h3>Lượt sử dụng trợ lý AI</h3>
                    {usage?.items.length ? (
                      <div className="table-scroll">
                        <table>
                          <thead>
                            <tr><th>Yêu cầu</th><th>Loại / trạng thái</th><th>Chi phí đã biết</th><th>Giữ chỗ</th></tr>
                          </thead>
                          <tbody>
                            {usage.items.map(item => (
                              <tr key={item.id}>
                                <td>{item.id.slice(0, 12)}</td>
                                <td>{actionLabel(item.action)} / {statusLabel(item.status)}</td>
                                <td>{item.actual_micro_usd == null ? 'Chưa biết' : `${(item.actual_micro_usd / 1e6).toFixed(6)} USD`}</td>
                                <td>{item.actual_micro_usd == null ? `${(item.reservation_micro_usd / 1e6).toFixed(6)} USD` : 'Đã quyết toán'}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    ) : <p className="muted">Chưa có yêu cầu AI trong bộ lọc.</p>}
                    <div className="dialog-actions dashboard-actions">
                      <button type="button" disabled={usageOffset === 0} onClick={() => setUsageOffset(value => Math.max(0, value - 25))}>Trang trước</button>
                      <button type="button" disabled={!usage?.next_cursor} onClick={() => setUsageOffset(value => value + 25)}>Trang sau</button>
                    </div>
                  </section>

                  {current.limitations.length > 0 && (
                    <ul className="report-limitations">{current.limitations.map(item => <li key={item}>{item}</li>)}</ul>
                  )}
                </div>
              )}
            </div>
          )}
        </section>

        <aside className="dash-panel dash-panel-alerts" aria-label="Cảnh báo commit">
          <div className="dash-alerts-head">
            <div className="dash-alerts-title">
              <h2>Cảnh báo</h2>
              <span className="dash-live-dot" title="Tự động cập nhật liên tục mỗi 15 giây" aria-label="Đang tự động cập nhật" />
            </div>
            <button
              type="button"
              className="dash-sync-btn"
              disabled={syncingCommits || !activeProjectIdsKey}
              onClick={() => void handleManualSyncCommits()}
            >
              {syncingCommits ? 'Đang kiểm tra…' : '↻ Kiểm tra commit mới'}
            </button>
          </div>

          <div className="dash-alerts-tabs" role="tablist" aria-label="Lọc cảnh báo">
            <button
              type="button"
              role="tab"
              aria-selected={alertTab === 'mine'}
              className={alertTab === 'mine' ? 'is-active' : ''}
              onClick={() => setAlertTab('mine')}
            >
              <span>Của bạn</span>
              <span className={`dash-alert-tab-count${myAlerts.length > 0 ? ' is-warn' : ''}`}>({myAlerts.length})</span>
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={alertTab === 'all'}
              className={alertTab === 'all' ? 'is-active' : ''}
              onClick={() => setAlertTab('all')}
            >
              <span>Tất cả</span>
              <span className="dash-alert-tab-count">({notifications.length})</span>
            </button>
          </div>

          <div className="dash-alerts-body">
            {visibleAlerts.length > 0 ? (
              <ul className="dash-v2-alert-list">
                {visibleAlerts.map(item => {
                  const latestCommit = item.commits[0]
                  const headline = latestCommit?.message || `${item.commit_count} commit mới (${item.target_commit.slice(0, 8)})`
                  const stamp = latestCommit?.date || item.created_at
                  const badge = extractCommitBadge(item)
                  const isUnread = !item.read_at
                  return (
                    <li
                      key={item.id}
                      className={`dash-v2-alert${item.touches_my_scope ? ' is-focus' : ''}${isUnread ? ' is-unread' : ''}`}
                    >
                      <div className="dash-v2-alert-top">
                        <div className="dash-v2-alert-origin">
                          <span className={`dash-v2-alert-dot${item.touches_my_scope ? ' is-warn' : isUnread ? ' is-emerald' : ''}`} aria-hidden="true" />
                          <strong>{item.project_title}</strong>
                          <span className="dash-v2-alert-ref">{badge}</span>
                        </div>
                        <time dateTime={stamp} title={new Date(stamp).toLocaleString('vi-VN')}>
                          {formatAlertStamp(stamp, nowMs)}
                        </time>
                      </div>
                      <p className="dash-v2-alert-msg">{headline}</p>
                      <div className="dash-v2-alert-foot">
                        <div className="dash-v2-alert-tags">
                          {item.touches_my_scope ? (
                            <span className="dash-v2-scope-tag">Chạm vùng bạn</span>
                          ) : (
                            <span className="dash-v2-branch-tag">{item.branch}</span>
                          )}
                          {item.my_ack && (
                            <span className="dash-v2-ack-tag">
                              {item.my_ack.status === 'verified_safe' ? '✓ Đã xác nhận' : '⚠ Cần trao đổi'}
                            </span>
                          )}
                        </div>
                        <div className="dash-v2-alert-actions">
                          <Link className="dash-v2-check-link" to={impactAlertHref(item)}>
                            Kiểm tra →
                          </Link>
                          {isUnread && (
                            <button
                              type="button"
                              className="dash-v2-read-btn"
                              disabled={markingId === item.id}
                              aria-label={`Đánh dấu đã đọc thông báo của ${item.project_title}`}
                              title="Đánh dấu đã đọc"
                              onClick={() => void markNotificationRead(item.id)}
                            >
                              ✓
                            </button>
                          )}
                        </div>
                      </div>
                    </li>
                  )
                })}
              </ul>
            ) : (
              <div className="dash-alerts-empty-v2">
                <p>
                  {alertTab === 'mine'
                    ? 'Chưa có commit mới nào chạm vào vùng thư mục bạn phụ trách.'
                    : 'Chưa có cảnh báo commit nào. Khi dự án có commit mới từ GitHub, thẻ cảnh báo sẽ xuất hiện ngay tại đây.'}
                </p>
              </div>
            )}
          </div>

          <footer className="dash-alerts-footer">
            <Link to="/app/members">Cấu hình phạm vi phụ trách</Link>
          </footer>
        </aside>
      </div>
    </section>
  )
}
