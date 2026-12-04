import { actionLabel, statusLabel } from '../../content/presentation'
import { useEffect, useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import { Link, useSearchParams } from 'react-router-dom'
import type { components } from '../../types/generated'
import { productDownload, productRequest } from '../auth/authClient'
import { useAuth } from '../auth/authContext'
import { FormNotice } from '../auth/AuthViews'
import { WorkspaceIcon } from '../../components/WorkspaceIcon'
import { DashboardCharts } from './DashboardCharts'
import './dashboard.css'

type Summary = components['schemas']['Dashboard']
type Page = components['schemas']['RunPage']
type Projects = components['schemas']['ProjectPage']
type Usage = components['schemas']['UsagePage']
type NotificationPage = components['schemas']['CommitNotificationPage']
type NotificationItem = components['schemas']['CommitNotificationItem']
type UnreadCount = components['schemas']['UnreadCountView']

function RunTable({ items }: { items: Page['items'] }) {
  return <div className="table-scroll"><table><thead><tr><th>Run</th><th>Commit</th><th>Tĩnh / AI</th><th>Bắt đầu</th></tr></thead><tbody>{items.map(run => <tr key={run.id}><td><Link to={`/app/projects/${run.project_id}/runs/${run.id}`}>{run.id.slice(0, 12)}</Link></td><td>{run.base.slice(0, 8)} → {run.target.slice(0, 8)}</td><td>{run.status} / {run.ai_status}</td><td>{new Date(run.started_at).toLocaleString()}</td></tr>)}</tbody></table></div>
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

export function Dashboard() {
  const { state: authState } = useAuth()
  const displayName = authState.kind === 'user' ? authState.user.display_name : ''
  const [params, setParams] = useSearchParams()
  const viewId = params.get('view') ?? ''
  const [summary, setSummary] = useState<Summary | null>(null)
  const [rows, setRows] = useState<Page | null>(null)
  const [projects, setProjects] = useState<Projects['items']>([])
  const [projectsStatus, setProjectsStatus] = useState<'loading' | 'ready' | 'unavailable'>('loading')
  const [notifications, setNotifications] = useState<NotificationItem[]>([])
  const [unreadCounts, setUnreadCounts] = useState<UnreadCount | null>(null)
  const [project, setProject] = useState('')
  const [days, setDays] = useState('30')
  const [status, setStatus] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [offset, setOffset] = useState(0)
  const [usage, setUsage] = useState<Usage | null>(null)
  const [usageOffset, setUsageOffset] = useState(0)
  const [printRows, setPrintRows] = useState<Page['items']>([])
  const flight = useRef(false)

  useEffect(() => {
    let active = true
    Promise.all([productRequest<Projects>('/projects?archived=false&limit=100'), productRequest<Projects>('/projects?archived=true&limit=100')])
      .then(values => { if (active) { setProjects(values.flatMap(value => value.items)); setProjectsStatus('ready') } })
      .catch(() => { if (active) setProjectsStatus('unavailable') })
    return () => { active = false }
  }, [])

  useEffect(() => {
    let active = true
    Promise.all([
      fetch('/api/v1/notifications?limit=4', { credentials: 'same-origin', cache: 'no-store' })
        .then(res => (res.ok ? res.json() : null))
        .catch(() => null),
      fetch('/api/v1/notifications/unread-count', { credentials: 'same-origin', cache: 'no-store' })
        .then(res => (res.ok ? res.json() : null))
        .catch(() => null),
    ]).then(([notifPage, counts]: [NotificationPage | null, UnreadCount | null]) => {
      if (!active) return
      if (notifPage && Array.isArray(notifPage.items)) setNotifications(notifPage.items)
      if (counts && typeof counts.total_badge === 'number') setUnreadCounts(counts)
    })
    return () => { active = false }
  }, [])

  useEffect(() => {
    if (!viewId) return
    let active = true
    Promise.all([productRequest<Summary>(`/reporting/views/${viewId}`), productRequest<Page>(`/reporting/views/${viewId}/runs?offset=${offset}`)])
      .then(([value, page]) => { if (active) { setSummary(value); setRows(page) } })
      .catch(cause => { if (active) setError(cause instanceof Error ? cause.message : 'Chưa đọc được tổng quan.') })
    return () => { active = false }
  }, [viewId, offset])

  useEffect(() => {
    if (!viewId) return
    let active = true
    productRequest<Usage>(`/reporting/views/${viewId}/usage?offset=${usageOffset}`).then(value => { if (active) setUsage(value) }).catch(cause => { if (active) setError(cause instanceof Error ? cause.message : 'Chưa đọc được usage.') })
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
      setSummary(value); setRows(null); setOffset(0); setUsageOffset(0); setPrintRows([]); setParams({ view: value.snapshot_id })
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
  const activeProjects = projects.filter(item => !item.archived)
  const archivedCount = projects.length - activeProjects.length
  const ownedCount = activeProjects.filter(item => item.access_role !== 'member').length
  const memberCount = activeProjects.length - ownedCount
  const focusUnread = unreadCounts?.focus_unread ?? 0
  const totalUnread = unreadCounts?.total_badge ?? 0

  async function print() {
    if (!current || current.total_runs > 10000 || flight.current) return
    flight.current = true; setBusy(true); setError('')
    try {
      const items: Page['items'] = []
      for (let index = 0; index < current.stored_rows; index += 100) {
        const page = await productRequest<Page>(`/reporting/views/${current.snapshot_id}/runs?offset=${index}&limit=100`)
        items.push(...page.items)
      }
      flushSync(() => setPrintRows(items))
      window.print()
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Chưa chuẩn bị được bản in.') }
    finally { flight.current = false; setBusy(false) }
  }

  const filterForm = (
    <form className="auth-card dashboard-filters" onSubmit={apply} aria-busy={busy}>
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
      <label>Trạng thái phân tích
        <select value={status} onChange={event => setStatus(event.target.value)}>
          <option value="">Tất cả</option>
          {['queued', 'running', 'completed', 'failed', 'interrupted'].map(value => <option key={value} value={value}>{statusLabel(value)}</option>)}
        </select>
      </label>
      <button disabled={busy} className="primary-button">{busy ? 'Đang đọc…' : 'Cập nhật tổng quan'}</button>
    </form>
  )

  return (
    <section className="dashboard-page">
      <div className="page-title-row dash-hero">
        <div>
          <p className="eyebrow">KHÔNG GIAN LÀM VIỆC</p>
          <h1>Tổng quan</h1>
          <p>{displayName ? `Xin chào ${displayName} — quản lý dự án, cảnh báo ảnh hưởng và kết quả phân tích của bạn.` : 'Các dự án và kết quả phân tích của bạn.'}</p>
        </div>
        <div className="dash-hero-actions">
          <Link className="secondary-action" to="/app/projects?create=1">+ Tạo dự án</Link>
          <Link className="primary-button" to="/app/projects">Mở dự án →</Link>
        </div>
      </div>

      {error && <FormNotice error>{error}</FormNotice>}

      {!current && (
        <>
          <div className="dashboard-telemetry" aria-label="Tóm tắt không gian làm việc">
            <article className="auth-card dash-stat-card">
              <div className="dash-stat-head">
                <span>Dự án đang hoạt động</span>
                <span className="dash-stat-pill is-emerald">AST sẵn sàng</span>
              </div>
              <strong>{projectsStatus === 'ready' ? activeProjects.length : '—'}</strong>
              <small>
                {projectsStatus === 'ready'
                  ? `${ownedCount} làm chủ · ${memberCount} tham gia`
                  : 'Đang đồng bộ danh sách repo'}
              </small>
            </article>

            <article className={`auth-card dash-stat-card${focusUnread > 0 ? ' is-alert' : ''}`}>
              <div className="dash-stat-head">
                <span>Cảnh báo chạm vùng</span>
                <span className={`dash-stat-pill${focusUnread > 0 ? ' is-warn' : ''}`}>
                  {focusUnread > 0 ? `${focusUnread} cần xem` : 'Ổn định'}
                </span>
              </div>
              <strong>{unreadCounts ? totalUnread : '—'}</strong>
              <small>
                {focusUnread > 0
                  ? `${focusUnread} thông báo chạm vùng bạn phụ trách`
                  : 'Chưa có cảnh báo ảnh hưởng mới'}
              </small>
            </article>

            <article className="auth-card dash-stat-card">
              <div className="dash-stat-head">
                <span>Dự án đã lưu trữ</span>
                <span className="dash-stat-pill">Chỉ đọc</span>
              </div>
              <strong>{projectsStatus === 'ready' ? archivedCount : '—'}</strong>
              <small>Giữ nguyên lịch sử phân tích &amp; báo cáo</small>
            </article>

            <article className="auth-card dash-stat-card">
              <div className="dash-stat-head">
                <span>Chế độ phân tích</span>
                <span className="dash-stat-pill is-emerald">Bằng chứng thật</span>
              </div>
              <strong>AST · AI</strong>
              <small>Phân tích tĩnh chạy trước, giải thích AI opt-in</small>
            </article>
          </div>

          <div className="dash-bento">
            <div className="dash-bento-main">
              <section className="auth-card dashboard-projects">
                <div className="section-heading">
                  <div className="dash-section-title">
                    <h2>Tiếp tục với dự án</h2>
                    {projectsStatus === 'ready' && <span className="dash-count-pill">{activeProjects.length}</span>}
                  </div>
                  <Link to="/app/projects">Xem tất cả →</Link>
                </div>

                {projectsStatus === 'loading' ? (
                  <p role="status">Đang tải dự án…</p>
                ) : projectsStatus === 'unavailable' ? (
                  <p>Chưa đọc được danh sách dự án. <Link to="/app/projects">Mở trang dự án để thử lại.</Link></p>
                ) : activeProjects.length > 0 ? (
                  <ul className="dash-proj-list">
                    {activeProjects.slice(0, 5).map(item => {
                      const slug = item.repository_url.replace('https://github.com/', '')
                      const isMember = item.access_role === 'member'
                      return (
                        <li key={item.id} className="dash-proj-item">
                          <Link className="dash-proj-main" to={`/app/projects/${item.id}`}>
                            <span className="dashboard-project-icon"><WorkspaceIcon name="projects" /></span>
                            <span className="dash-proj-identity">
                              <strong>{item.title}</strong>
                              <small>{slug}</small>
                            </span>
                          </Link>
                          <div className="dash-proj-jumps" aria-label={`Lối tắt cho ${item.title}`}>
                            <span className={`role-pill ${isMember ? 'is-member' : 'is-owner'}`}>
                              {isMember ? 'Thành viên' : 'Chủ dự án'}
                            </span>
                            <Link className="dash-jump-pill" to={`/app/projects/${item.id}?section=explorer&mode=architecture`}>
                              Kiến trúc
                            </Link>
                            <Link className="dash-jump-pill" to={`/app/projects/${item.id}?section=explorer&mode=dependencies`}>
                              Ảnh hưởng
                            </Link>
                            <Link className="dash-jump-pill" to={`/app/projects/${item.id}?section=updates`}>
                              Nhật ký
                            </Link>
                          </div>
                        </li>
                      )
                    })}
                  </ul>
                ) : (
                  <div className="dashboard-projects-empty">
                    <WorkspaceIcon name="projects" />
                    <p>Chưa có dự án đang hoạt động.</p>
                    <Link to="/app/projects">Tạo hoặc khôi phục dự án</Link>
                  </div>
                )}
              </section>

              <section className="dash-analytics-block" aria-label="Bộ lọc thống kê phân tích">
                <div className="dash-analytics-head">
                  <div>
                    <h2>Thống kê lượt phân tích &amp; chi phí</h2>
                    <p>Lọc theo dự án, khoảng thời gian và trạng thái để xem biểu đồ hoặc xuất CSV/PDF.</p>
                  </div>
                </div>
                {filterForm}
              </section>
            </div>

            <aside className="dash-bento-side">
              <section className="auth-card dash-alerts-card" aria-label="Cảnh báo và cập nhật nhóm">
                <div className="section-heading">
                  <h2>Cảnh báo &amp; cập nhật nhóm</h2>
                  {focusUnread > 0 && <span className="dash-stat-pill is-warn">{focusUnread} mới</span>}
                </div>
                {notifications.length > 0 ? (
                  <ul className="dash-alert-list">
                    {notifications.map(item => {
                      const headline = item.commits[0]?.message || `${item.commit_count} commit mới (${item.target_commit.slice(0, 8)})`
                      return (
                        <li key={item.id} className={`dash-alert-row${item.touches_my_scope ? ' is-focus' : ''}${item.read_at ? '' : ' is-unread'}`}>
                          <div className="dash-alert-top">
                            <strong>{item.project_title}</strong>
                            <time dateTime={item.created_at}>
                              {new Date(item.created_at).toLocaleDateString('vi-VN', { day: '2-digit', month: '2-digit' })}
                            </time>
                          </div>
                          <p className="dash-alert-msg">{headline}</p>
                          <div className="dash-alert-foot">
                            <div className="dash-alert-badges">
                              {item.touches_my_scope && <span className="dash-stat-pill is-warn">Chạm vùng bạn</span>}
                              {item.my_ack && (
                                <span className="dash-stat-pill is-emerald">
                                  {item.my_ack.status === 'verified_safe' ? '✓ Đã xác nhận' : '⚠ Cần trao đổi'}
                                </span>
                              )}
                            </div>
                            <Link className="dash-alert-link" to={impactAlertHref(item)}>
                              Kiểm tra →
                            </Link>
                          </div>
                        </li>
                      )
                    })}
                  </ul>
                ) : (
                  <div className="dash-alerts-empty">
                    <p>Chưa có cảnh báo commit nào. Khi thành viên đẩy thay đổi chạm thư mục bạn phụ trách, cảnh báo 2 chiều sẽ hiển thị ngay tại đây.</p>
                    <Link className="secondary-action" to="/app/projects">Cấu hình phạm vi trong dự án</Link>
                  </div>
                )}
              </section>

              <section className="auth-card dashboard-start-guide">
                <div className="dash-guide-head">
                  <span className="dashboard-guide-icon"><WorkspaceIcon name="reports" /></span>
                  <div>
                    <h2>Xem lại kết quả phân tích</h2>
                    <p>Mở file JSON đã xuất để đọc báo cáo offline hoặc xem biểu đồ xu hướng theo bộ lọc.</p>
                  </div>
                </div>
                <div className="dash-guide-actions">
                  <Link className="secondary-action" to="/reports">Mở báo cáo đã lưu</Link>
                  <button type="button" disabled={busy} onClick={() => void apply()}>
                    {busy ? 'Đang tải biểu đồ…' : 'Xem biểu đồ'}
                  </button>
                </div>
              </section>
            </aside>
          </div>
        </>
      )}

      {current && (
        <>
          {filterForm}
          <div className="report-provenance">
            <h2>Dữ liệu phiên bản báo cáo</h2>
            <p>Chốt lúc {new Date(current.filters.as_of).toLocaleString()} · múi giờ {current.filters.timezone}</p>
            <p>{current.filters.start} → {current.filters.end} · project {current.filters.project_id ?? 'tất cả'} · status {current.filters.status ?? 'tất cả'}</p>
          </div>
          <div className="dashboard-kpis">
            {[['Lượt phân tích', current.total_runs], ['Dự án có run', current.project_count], ['Chi phí đã biết (USD)', current.known_actual_micro_usd == null ? 'N/A' : (current.known_actual_micro_usd / 1e6).toFixed(6)], ['Bản ghi chưa biết chi phí', current.unknown_actual_count]].map(([label, value]) => (
              <a href={label === 'Lượt phân tích' || label === 'Dự án có run' ? '#dashboard-runs' : '#dashboard-usage'} className="auth-card" key={label}>
                <span>{label}</span>
                <strong>{value}</strong>
                <small>Xem bản ghi cùng bộ lọc ↓</small>
              </a>
            ))}
          </div>
          <p>Khoản giữ chỗ chưa quyết toán: {(current.reservation_micro_usd / 1e6).toFixed(6)} USD. Đây không phải chi phí thực tế.</p>
          <DashboardCharts summary={current} />
          <div className="dialog-actions dashboard-actions">
            <button disabled={busy || current.total_runs > 10000} onClick={() => void csv()}>Xuất toàn bộ CSV theo bộ lọc</button>
            <button disabled={busy || current.total_runs > 10000} onClick={() => void print()}>In / Lưu PDF</button>
          </div>
          <section className="auth-card" id="dashboard-runs">
            <h2>Run trong dữ liệu phiên bản</h2>
            <div className="screen-only"><RunTable items={rows?.items ?? []} /></div>
            <div className="print-only"><RunTable items={printRows} /></div>
            {rows?.items.length === 0 && <p>Không có run khớp bộ lọc.</p>}
            <div className="dialog-actions dashboard-actions">
              <button disabled={offset === 0} onClick={() => setOffset(value => Math.max(0, value - 25))}>Trang trước</button>
              <button disabled={!rows?.next_cursor} onClick={() => setOffset(value => value + 25)}>Trang tiếp</button>
            </div>
          </section>
          <section id="dashboard-usage" className="auth-card">
            <h2>Lượt sử dụng trợ lý</h2>
            {usage?.items.length ? (
              <div className="table-scroll">
                <table>
                  <thead><tr><th>Yêu cầu</th><th>Loại / trạng thái</th><th>Chi phí đã biết</th><th>Giữ chỗ chưa quyết toán</th></tr></thead>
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
            ) : <p>Chưa có yêu cầu AI trong bộ lọc.</p>}
            <div className="dialog-actions dashboard-actions">
              <button disabled={usageOffset === 0} onClick={() => setUsageOffset(value => Math.max(0, value - 25))}>Trang trước</button>
              <button disabled={!usage?.next_cursor} onClick={() => setUsageOffset(value => value + 25)}>Trang sau</button>
            </div>
          </section>
          <ul className="report-limitations">{current.limitations.map(item => <li key={item}>{item}</li>)}</ul>
          <p>Dữ liệu phiên bản hết hạn sau 24 giờ; refresh dữ liệu bằng nút Cập nhật tổng quan.</p>
        </>
      )}
    </section>
  )
}
