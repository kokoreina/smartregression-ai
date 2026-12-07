import { progressLabel } from '../../content/presentation'
import { RepositorySyncContext as Context, useRepositorySync } from './repositorySyncContext'
import { useCallback, useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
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

function extractRealPrTag(message?: string | null): string | null {
  const first = (message ?? '').split('\n')[0]?.trim() ?? ''
  const mergeMatch = first.match(/Merge pull request #(\d+)/i)
  if (mergeMatch?.[1]) return `PR #${mergeMatch[1]}`
  const squashMatch = first.match(/\(#(\d+)\)\s*$/)
  if (squashMatch?.[1]) return `PR #${squashMatch[1]}`
  return null
}

function formatRelativeTime(iso?: string | null): string {
  if (!iso) return ''
  const ms = Date.parse(iso)
  if (Number.isNaN(ms)) return ''
  const diffSec = Math.max(0, Math.floor((Date.now() - ms) / 1000))
  if (diffSec < 60) return 'Vừa xong'
  const mins = Math.floor(diffSec / 60)
  if (mins < 60) return `${mins} phút trước`
  const hours = Math.floor(mins / 60)
  if (hours < 24) return `${hours} giờ trước`
  const days = Math.floor(hours / 24)
  if (days < 30) return `${days} ngày trước`
  const months = Math.floor(days / 30)
  if (months < 12) return `${months} tháng trước`
  return new Date(ms).toLocaleDateString('vi-VN')
}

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
  const [popoverOpen, setPopoverOpen] = useState(false)
  const [shaDraft, setShaDraft] = useState('')
  const [shaError, setShaError] = useState('')
  const detailsRef = useRef<HTMLDivElement | null>(null)
  useEffect(() => { const timer = window.setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(timer) }, [])
  useEffect(() => {
    if (!popoverOpen) return
    const onPointerDown = (event: MouseEvent) => {
      if (detailsRef.current && !detailsRef.current.contains(event.target as Node)) setPopoverOpen(false)
    }
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setPopoverOpen(false)
    }
    document.addEventListener('mousedown', onPointerDown)
    document.addEventListener('keydown', onKeyDown)
    return () => {
      document.removeEventListener('mousedown', onPointerDown)
      document.removeEventListener('keydown', onKeyDown)
    }
  }, [popoverOpen])
  if (!value?.supported || !value.status) return null
  const { status } = value, repo = status.repository, commits = repo?.commits ?? [], latestCommit = commits[0], latest = latestCommit?.sha
  const mode = params.get('mode') ?? 'architecture'
  const system = mode === 'architecture' && !!value.architecture
  const readJob = system ? value.architecture?.job : status.read_job
  const prepared = system ? value.architecture?.document?.commit : status.prepared_commit
  const activeSha = mode === 'architecture'
    ? (params.get('artifact_commit') || prepared || latest || '')
    : (params.get('commit') || prepared || latest || '')
  const commitTitle = (msg?: string | null) => {
    const first = (msg ?? '').split('\n')[0]?.trim() ?? ''
    return first || 'Commit không có mô tả'
  }
  const pending = running(status.check?.status), reading = running(readJob?.status)
  const until = Math.max(status.retry_at ? Date.parse(status.retry_at) : 0, status.check ? Date.parse(status.check.created_at) + 60000 : 0)
  const seconds = Math.max(0, Math.ceil((until - now) / 1000))
  const code = status.error_code ?? status.check?.error_code
  async function read() {
    const job = await value?.readLatest(system)
    if (job) setParams(previous => { const next = new URLSearchParams(previous); next.delete('artifact_commit'); if (next.get('mode') && next.get('mode') !== 'architecture') { next.set('commit', job.commit); for (const k of ['path', 'scope', 'base', 'job']) next.delete(k) }; return next })
  }
  const hasUpdate = Boolean(latest && prepared !== latest)
  const openPrs = repo?.open_pull_requests ?? []
  function openPr(headSha: string) {
    setParams(previous => {
      const next = new URLSearchParams(previous)
      next.set('section', 'explorer')
      next.set('mode', 'dependencies')
      next.set('commit', headSha)
      for (const k of ['path', 'scope', 'base', 'job', 'artifact_commit']) next.delete(k)
      return next
    })
    setPopoverOpen(false)
  }
  function openFirstPr() {
    const pr = openPrs[0]
    if (!pr) return
    openPr(pr.head_sha)
  }
  function selectVersion(sha: string) {
    const clean = sha.trim().toLowerCase()
    if (!clean) return
    setParams(previous => {
      const next = new URLSearchParams(previous)
      const currentMode = next.get('mode') ?? 'architecture'
      if (currentMode === 'architecture') {
        if (latest && clean === latest.toLowerCase()) next.delete('artifact_commit')
        else next.set('artifact_commit', clean)
      } else {
        next.set('commit', clean)
        for (const k of ['path', 'scope', 'base', 'job', 'artifact_commit']) next.delete(k)
      }
      return next
    })
    setShaDraft('')
    setShaError('')
    setPopoverOpen(false)
  }
  function handleJumpSha(event: FormEvent) {
    event.preventDefault()
    const raw = shaDraft.trim().toLowerCase()
    if (!raw) return
    const matched = commits.find(item => item.sha.toLowerCase().startsWith(raw))
    if (matched) {
      selectVersion(matched.sha)
      return
    }
    if (/^[0-9a-f]{40}$/.test(raw)) {
      selectVersion(raw)
      return
    }
    setShaError('Nhập đủ 40 ký tự SHA hoặc tiền tố khớp phiên bản gần đây.')
  }
  const activeIdx = activeSha ? commits.findIndex(c => c.sha === activeSha) : -1
  const olderCommits = commits.slice(1, 12)
  const triggerChipLabel = activeSha
    ? activeIdx === 0
      ? `Mới nhất · ${activeSha.slice(0, 7)}`
      : activeSha.slice(0, 7)
    : ''
  const scheduleSummary = status.paused
    ? 'Tạm ngừng'
    : status.automatic
      ? 'Tự động 10p'
      : 'Thủ công'

  function renderCommitCard(item: NonNullable<Overview['commits'][number]>, isLatest: boolean) {
    const isSelected = activeSha === item.sha
    const prTag = extractRealPrTag(item.message)
    const rel = formatRelativeTime(item.date)
    const author = item.author_login || item.author_name || ''
    return (
      <button
        key={item.sha}
        type="button"
        className={`rs-commit-item${isSelected ? ' is-active' : ''}`}
        onClick={() => selectVersion(item.sha)}
      >
        <span className="rs-commit-top">
          <span className="rs-commit-ids">
            {isLatest && <span className="rs-commit-tag is-latest">Mới nhất</span>}
            {prTag && <span className="rs-commit-tag is-pr-ref">{prTag}</span>}
            <code className="rs-commit-sha">{item.sha.slice(0, 7)}</code>
          </span>
          <span className="rs-commit-right">
            {rel && <span className="rs-commit-time">{rel}</span>}
            {isSelected && <span className="rs-commit-check" aria-label="Đang xem">✓</span>}
          </span>
        </span>
        <span className="rs-commit-msg">{commitTitle(item.message)}</span>
        {author && <span className="rs-commit-sub">{author}</span>}
      </button>
    )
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
        <div className={`repository-sync-details${popoverOpen ? ' is-open' : ''}`} ref={detailsRef}>
          <button
            type="button"
            className="repository-sync-trigger"
            aria-expanded={popoverOpen}
            aria-haspopup="dialog"
            onClick={() => setPopoverOpen(prev => !prev)}
          >
            <span>Chi tiết phiên bản</span>
            {triggerChipLabel && (
              <span className="repository-sync-trigger-chip">{triggerChipLabel}</span>
            )}
            <svg className="repository-sync-chevron" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <polyline points="6 9 12 15 18 9" />
            </svg>
          </button>
          <div className={`repository-sync-popover${popoverOpen ? ' is-open' : ''}`} role="dialog" aria-label="Chi tiết phiên bản">
            <form className="rs-sha-form" onSubmit={handleJumpSha}>
              <input
                type="text"
                className="rs-sha-input"
                value={shaDraft}
                onChange={e => { setShaDraft(e.target.value); if (shaError) setShaError('') }}
                placeholder="Dán mã SHA phiên bản khác..."
                aria-label="Dán mã SHA phiên bản khác"
                spellCheck={false}
              />
              <button type="submit" className="rs-sha-submit">Chuyển</button>
            </form>
            {shaError && <p className="rs-sha-error" role="alert">{shaError}</p>}

            <div className="rs-meta-strip">
              {repo?.full_name && (
                <span className="rs-meta-pill is-repo" title={repo.full_name}>{repo.full_name}</span>
              )}
              <span className="rs-meta-pill" title="Nhánh mặc định">
                <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                  <line x1="6" y1="3" x2="6" y2="15" />
                  <circle cx="18" cy="6" r="3" />
                  <circle cx="6" cy="18" r="3" />
                  <path d="M18 9a9 9 0 0 1-9 9" />
                </svg>
                {repo?.default_branch ?? 'Chưa xác định'}
              </span>
              <span className="rs-meta-pill">{openPrs.length} PR mở</span>
              <span className={`rs-meta-pill${status.paused ? ' is-warn' : ''}`}>{scheduleSummary}</span>
            </div>

            {openPrs.length > 0 && (
              <div className="rs-section">
                <div className="rs-section-label">PULL REQUEST ĐANG MỞ</div>
                <div className="rs-commit-list is-compact">
                  {openPrs.slice(0, 4).map(pr => (
                    <button
                      key={pr.number}
                      type="button"
                      className={`rs-commit-item${activeSha === pr.head_sha ? ' is-active' : ''}`}
                      onClick={() => openPr(pr.head_sha)}
                    >
                      <span className="rs-commit-top">
                        <span className="rs-commit-ids">
                          <span className="rs-commit-tag is-pr">PR #{pr.number}</span>
                          <code className="rs-commit-sha">{pr.head_sha.slice(0, 7)}</code>
                        </span>
                        <span className="rs-commit-right">
                          {pr.updated_at && <span className="rs-commit-time">{formatRelativeTime(pr.updated_at)}</span>}
                          {activeSha === pr.head_sha && <span className="rs-commit-check" aria-label="Đang xem">✓</span>}
                        </span>
                      </span>
                      <span className="rs-commit-msg">{pr.title || `Pull Request #${pr.number}`}</span>
                    </button>
                  ))}
                </div>
              </div>
            )}

            {latestCommit ? (
              <div className="rs-section">
                <div className="rs-section-label">COMMIT MỚI NHẤT</div>
                <div className="rs-latest-wrap">
                  {renderCommitCard(latestCommit, true)}
                </div>
              </div>
            ) : (
              <div className="rs-section">
                <div className="rs-section-label">COMMIT MỚI NHẤT</div>
                <p className="rs-empty-note">Chưa có danh sách commit từ GitHub.</p>
              </div>
            )}

            {olderCommits.length > 0 && (
              <div className="rs-section">
                <div className="rs-section-label">CÁC COMMIT TRƯỚC ĐÓ</div>
                <div className="rs-commit-list">
                  {olderCommits.map(item => renderCommitCard(item, false))}
                </div>
              </div>
            )}

            <div className="rs-popover-footer">
              {status.paused ? (
                <span>Dự án đã lưu trữ, tạm ngừng cập nhật.</span>
              ) : status.automatic && status.next_check_at ? (
                <span>Kiểm tra tiếp: {date(status.next_check_at)}</span>
              ) : (
                <span>Kiểm tra định kỳ chưa bật.</span>
              )}
              {status.automatic && status.worker_available === false && (
                <span className="rs-footer-warn">Tự động cập nhật đang gián đoạn — vẫn kiểm tra thủ công được.</span>
              )}
              {readJob && (
                <span>{progressLabel(readJob.status, readJob.phase)} {readJob.processed}/{readJob.total}</span>
              )}
              {code && <code className="rs-footer-code">{code}</code>}
            </div>
          </div>
        </div>
      </div>
    </div>
    {(value.error || code) && <p className="repository-sync-note" role="status">{value.error || errors[code ?? ''] || 'Chưa kiểm tra được bản mới. Bạn vẫn mở được dữ liệu đã lưu.'}</p>}
    {reading && readJob && <p className="repository-sync-note" role="status">{progressLabel(readJob.status, readJob.phase)} {readJob.total ? `${readJob.processed}/${readJob.total} file` : ''}</p>}
  </section>
}
