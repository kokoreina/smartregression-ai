import { progressLabel } from '../../content/presentation'
import { RepositorySyncContext as Context, useRepositorySync } from './repositorySyncContext'
import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { useSearchParams } from 'react-router-dom'
import type { components } from '../../types/generated'
import { AccountError, productRequest } from '../auth/authClient'
import { notifyRefresh } from './notificationEvents'
import './repositorySync.css'

type Status = components['schemas']['RepositorySyncStatus']
type Overview = components['schemas']['RepositoryOverview']
type Job = components['schemas']['RepositoryJob'] | components['schemas']['SystemJob']
type Architecture = components['schemas']['SystemArchitectureView']
const running = (status?: string) => ['queued', 'running', 'reading', 'parsing', 'summarizing'].includes(status ?? '')

export function RepositorySyncProvider({ projectId, archived = false, children }: { projectId: string; archived?: boolean; children: ReactNode }) {
  const [architecture, setArchitecture] = useState<Architecture | null>(null)
  const [status, setStatus] = useState<Status | null>(null), [overview, setOverview] = useState<Overview | null>(null)
  const [error, setError] = useState(''), [supported, setSupported] = useState(true), [busy, setBusy] = useState(false), [reading, setReading] = useState(false)
  const live = useRef(true), fetching = useRef(false), sending = useRef(false), readFlight = useRef(false), bootstrapped = useRef(false), supportedRef = useRef(true), lastHeadRef = useRef('')
  const base = `/projects/${projectId}`
  const syncLatestNotification = useCallback(async () => {
    if (archived) return
    try {
      await productRequest(`${base}/notifications/sync-latest`, 'POST', {})
      notifyRefresh()
    } catch {
      // Non-fatal: notification feed still refreshes cleanly on next poll
    }
  }, [base, archived])
  const refresh = useCallback(async () => {
    if (fetching.current || !supportedRef.current) return
    fetching.current = true
    try {
      const value = await productRequest<Status>(`${base}/repository-sync`)
      if (live.current) {
        setStatus(value)
        setOverview(value.repository ?? null)
        const nextHead = value.repository?.commits[0]?.sha ?? ''
        if (nextHead && lastHeadRef.current && nextHead !== lastHeadRef.current) {
          void syncLatestNotification()
        }
        if (nextHead) lastHeadRef.current = nextHead
      }
      try { const system = await productRequest<Architecture>(`${base}/architecture/system`); if (live.current) setArchitecture(system) } catch { /* Older API deployments retain structure and saved diagrams. */ }
    } catch (cause) {
      // A frontend deployed before/after the API can still read existing versioned data.
      if (cause instanceof AccountError && (cause.status === 404 || cause.code === 'repository_sync_unavailable')) {
        supportedRef.current = false
        if (live.current) setSupported(false)
        try { const old = await productRequest<Overview>(`${base}/repository`); if (live.current) setOverview(old) } catch { /* historical/offline views remain available */ }
      } else if (live.current) setError(cause instanceof Error ? cause.message : 'Chưa kiểm tra được thông tin repo.')
    } finally { fetching.current = false }
  }, [base, syncLatestNotification])
  const check = useCallback(async () => {
    if (sending.current || archived) return
    sending.current = true; setBusy(true); setError('')
    try {
      const value = await productRequest<Status>(`${base}/repository-sync/check`, 'POST', {})
      if (live.current) { setStatus(value); if (value.repository) setOverview(value.repository) }
      await syncLatestNotification()
    }
    catch (cause) { await refresh(); if (live.current) setError(cause instanceof Error ? cause.message : 'Chưa kiểm tra được GitHub.') }
    finally { sending.current = false; if (live.current) setBusy(false) }
  }, [base, archived, refresh, syncLatestNotification])
  useEffect(() => {
    live.current = true; const initial = window.setTimeout(() => void refresh(), 0)
    const focus = () => { if (!document.hidden) void refresh() }
    document.addEventListener('visibilitychange', focus)
    window.addEventListener('focus', focus)
    return () => { live.current = false; window.clearTimeout(initial); document.removeEventListener('visibilitychange', focus); window.removeEventListener('focus', focus) }
  }, [refresh])
  useEffect(() => {
    if (!status || archived || status.paused || status.cache_status !== 'empty' || bootstrapped.current || status.check) return
    bootstrapped.current = true; void check()
  }, [status, archived, check])
  useEffect(() => {
    if (!supported) return
    const interval = running(status?.check?.status) || running(status?.read_job?.status) || running(architecture?.job?.status) ? 3000 : 60000
    const timer = window.setInterval(() => { if (!document.hidden) void refresh() }, interval)
    return () => window.clearInterval(timer)
  }, [supported, status?.check?.status, status?.read_job?.status, architecture?.job?.status, refresh])
  async function readLatest(system = false) {
    const commit = overview?.commits[0]?.sha
    if (!commit || archived || readFlight.current) return null
    readFlight.current = true; setReading(true); setError('')
    try {
      const previous = system ? architecture?.job : status?.read_job
      const resume = previous?.commit === commit && ['failed', 'interrupted'].includes(previous.status)
      const path = system ? `${base}/architecture/system/jobs` : `${base}/analysis-jobs`
      const job = resume ? await productRequest<Job>(`${path}/${previous!.id}/resume`, 'POST', {}) : await productRequest<Job>(path, 'POST', system ? { commit, idempotency_key: `system-read-${commit}` } : { operation: 'index', commit, idempotency_key: `repository-read-${commit}` })
      if (live.current) { if (system) window.dispatchEvent(new Event('system-architecture-refresh')); await refresh() }
      return job
    } catch (cause) { if (live.current) setError(cause instanceof Error ? cause.message : 'Chưa đọc được phiên bản mới.'); return null }
    finally { readFlight.current = false; if (live.current) setReading(false) }
  }
  return <Context.Provider value={{ status, architecture, overview, error, supported, busy, reading, check, refresh, readLatest }}>{children}</Context.Provider>
}

function date(value?: string | null) { return value ? new Date(value).toLocaleString('vi-VN', { timeZoneName: 'short' }) : 'Chưa kiểm tra' }
const errors: Record<string, string> = {
  github_rate_limit: 'GitHub đang giới hạn truy cập. Dữ liệu đã lưu vẫn được giữ.',
  github_authentication_failed: 'Credential GitHub phía máy chủ không còn hợp lệ. Cần cập nhật cấu hình backend.',
  github_forbidden: 'GitHub từ chối quyền truy cập repo. Dữ liệu đã lưu vẫn còn.',
  github_repository_or_commit_not_found: 'Không tìm thấy hoặc không truy cập được repo trên GitHub.',
  github_unavailable: 'GitHub tạm thời chưa phản hồi. Đang giữ dữ liệu đã lưu.',
  github_timeout: 'Kết nối GitHub mất quá nhiều thời gian. Đang giữ dữ liệu đã lưu.',
}

export function RepositorySyncBanner() {
  const value = useRepositorySync(), [params, setParams] = useSearchParams(), [now, setNow] = useState(() => Date.now())
  useEffect(() => { const timer = window.setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(timer) }, [])
  if (!value?.supported || !value.status) return null
  const { status } = value, repo = status.repository, latestCommit = repo?.commits[0], latest = latestCommit?.sha
  const system = (params.get('mode') ?? 'architecture') === 'architecture' && !!value.architecture
  const readJob = system ? value.architecture?.job : status.read_job
  const prepared = system ? value.architecture?.document?.commit : status.prepared_commit
  const preparedIdx = prepared && repo?.commits ? repo.commits.findIndex(c => c.sha === prepared) : -1
  const preparedCommit = preparedIdx >= 0 ? repo?.commits[preparedIdx] : undefined
  const commitTitle = (msg?: string | null) => {
    const first = (msg ?? '').split('\n')[0]?.trim() ?? ''
    return first.length > 72 ? `${first.slice(0, 72)}…` : first
  }
  const pending = running(status.check?.status), reading = running(readJob?.status)
  const until = Math.max(status.retry_at ? Date.parse(status.retry_at) : 0, status.check ? Date.parse(status.check.created_at) + 60000 : 0)
  const seconds = Math.max(0, Math.ceil((until-now)/1000))
  const code = status.error_code ?? status.check?.error_code
  async function read() {
    const job = await value?.readLatest(system)
    if (job) setParams(previous => { const next = new URLSearchParams(previous); next.delete('artifact_commit'); if (next.get('mode') && next.get('mode') !== 'architecture') { next.set('commit', job.commit); for (const k of ['path', 'scope', 'base', 'job']) next.delete(k) }; return next })
  }
  const hasUpdate = Boolean(latest && prepared !== latest)
  const openPrs = repo?.open_pull_requests ?? []
  function openFirstPr() {
    const pr = openPrs[0]
    if (!pr) return
    setParams(previous => {
      const next = new URLSearchParams(previous)
      next.set('section', 'explorer')
      next.set('mode', 'dependencies')
      next.set('commit', pr.head_sha)
      for (const k of ['path', 'scope', 'base', 'job', 'artifact_commit']) next.delete(k)
      return next
    })
  }
  return <section className={`repository-sync${code ? ' is-stale' : ''}${hasUpdate ? ' is-update' : ''}`} aria-label="Cập nhật dữ liệu dự án">
    <div className="repository-sync-bar">
      <div className="repository-sync-summary">
        <span className="repository-sync-status"><span className="repository-sync-dot" aria-hidden="true" /><strong>{pending ? 'Đang kiểm tra cập nhật…' : hasUpdate ? 'Dự án có phiên bản mới' : 'Dữ liệu dự án đã lưu'}</strong></span>
        <small>Kiểm tra lần cuối: {date(status.last_success_at)}{openPrs.length > 0 ? ` · ${openPrs.length} PR đang mở` : ''}</small>
      </div>
      <div className="repository-sync-actions">
        {openPrs.length > 0 && <button type="button" className="repository-sync-pr-btn" onClick={openFirstPr}>⎇ {openPrs.length} PR đang mở →</button>}
        <button type="button" disabled={status.paused || value.busy || pending || seconds > 0} onClick={() => void value.check()}>{value.busy || pending ? 'Đang kiểm tra…' : seconds > 0 ? `Chờ ${seconds}s` : 'Kiểm tra cập nhật'}</button>
        {hasUpdate && <button type="button" className="primary-button" disabled={status.paused || value.reading || reading || params.has('artifact_commit')} onClick={() => void read()}>{value.reading || reading ? 'Đang đọc dữ liệu…' : 'Đọc phiên bản mới'}</button>}
        <details className="repository-sync-details"><summary>Chi tiết phiên bản</summary><div className="repository-sync-popover"><p>Nhánh: <strong>{repo?.default_branch ?? 'Chưa xác định'}</strong></p><p>Phiên bản mới nhất: <strong>{latestCommit ? (commitTitle(latestCommit.message) || 'Commit mới nhất') : 'Chưa xác định'}</strong><br /><code>{latest ? latest.slice(0, 10) : '—'}</code>{latestCommit?.date ? ` · ${date(latestCommit.date)}` : ''}</p><p>Pull Request đang mở: <strong>{openPrs.length}</strong></p><p>Dữ liệu đang xem: <strong>{preparedCommit ? `${preparedIdx === 0 ? 'Bản mới nhất (#1)' : `Commit gần thứ #${preparedIdx + 1}`} — ${commitTitle(preparedCommit.message)}` : prepared ? 'Đã lưu' : 'Chưa đọc'}</strong><br /><code>{prepared ? prepared.slice(0, 10) : 'Chưa đọc'}</code>{preparedCommit?.date ? ` · ${date(preparedCommit.date)}` : ''}</p><p>{status.paused ? 'Dự án đã lưu trữ, tạm ngừng cập nhật.' : status.automatic ? `Tự kiểm tra khoảng 10 phút/lần. Lần tiếp theo: ${date(status.next_check_at)}.` : 'Kiểm tra định kỳ chưa bật.'}</p>{status.automatic && status.worker_available === false && <p>Tự động cập nhật đang bị gián đoạn. Bạn vẫn kiểm tra thủ công được.</p>}{readJob && <p>{progressLabel(readJob.status, readJob.phase)} {readJob.processed}/{readJob.total}</p>}{code && <code>{code}</code>}</div></details>
      </div>
    </div>
    {(value.error || code) && <p className="repository-sync-note" role="status">{value.error || errors[code ?? ''] || 'Chưa kiểm tra được bản mới. Bạn vẫn mở được dữ liệu đã lưu.'}</p>}
    {reading && readJob && <p className="repository-sync-note" role="status">{progressLabel(readJob.status, readJob.phase)} {readJob.total ? `${readJob.processed}/${readJob.total} file` : ''}</p>}
  </section>
}
