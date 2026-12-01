import { RepositorySyncContext as Context, useRepositorySync } from './repositorySyncContext'
import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { useSearchParams } from 'react-router-dom'
import type { components } from '../../types/generated'
import { AccountError, productRequest } from '../auth/authClient'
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
  const live = useRef(true), fetching = useRef(false), sending = useRef(false), readFlight = useRef(false), bootstrapped = useRef(false), supportedRef = useRef(true)
  const base = `/projects/${projectId}`
  const refresh = useCallback(async () => {
    if (fetching.current || !supportedRef.current) return
    fetching.current = true
    try {
      const value = await productRequest<Status>(`${base}/repository-sync`)
      if (live.current) { setStatus(value); setOverview(value.repository ?? null) }
      try { const system = await productRequest<Architecture>(`${base}/architecture/system`); if (live.current) setArchitecture(system) } catch { /* Older API deployments retain structure and saved diagrams. */ }
    } catch (cause) {
      // A frontend deployed before/after the API can still read existing versioned data.
      if (cause instanceof AccountError && (cause.status === 404 || cause.code === 'repository_sync_unavailable')) {
        supportedRef.current = false
        if (live.current) setSupported(false)
        try { const old = await productRequest<Overview>(`${base}/repository`); if (live.current) setOverview(old) } catch { /* historical/offline views remain available */ }
      } else if (live.current) setError(cause instanceof Error ? cause.message : 'Chưa kiểm tra được thông tin repo.')
    } finally { fetching.current = false }
  }, [base])
  const check = useCallback(async () => {
    if (sending.current || archived) return
    sending.current = true; setBusy(true); setError('')
    try { const value = await productRequest<Status>(`${base}/repository-sync/check`, 'POST', {}); if (live.current) { setStatus(value); if (value.repository) setOverview(value.repository) } }
    catch (cause) { await refresh(); if (live.current) setError(cause instanceof Error ? cause.message : 'Chưa kiểm tra được GitHub.') }
    finally { sending.current = false; if (live.current) setBusy(false) }
  }, [base, archived, refresh])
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
  const { status } = value, repo = status.repository, latest = repo?.commits[0]?.sha
  const system = (params.get('mode') ?? 'architecture') === 'architecture' && !!value.architecture
  const readJob = system ? value.architecture?.job : status.read_job
  const prepared = system ? value.architecture?.document?.commit : status.prepared_commit
  const pending = running(status.check?.status), reading = running(readJob?.status)
  const until = Math.max(status.retry_at ? Date.parse(status.retry_at) : 0, status.check ? Date.parse(status.check.created_at) + 60000 : 0)
  const seconds = Math.max(0, Math.ceil((until-now)/1000))
  const code = status.error_code ?? status.check?.error_code
  async function read() {
    const job = await value?.readLatest(system)
    if (job) setParams(previous => { const next = new URLSearchParams(previous); next.delete('artifact_commit'); if (next.get('mode') && next.get('mode') !== 'architecture') { next.set('commit', job.commit); for (const k of ['path', 'scope', 'base', 'job']) next.delete(k) }; return next })
  }
  return <section className={`repository-sync${code ? ' is-stale' : ''}`} aria-label="Phiên bản và đồng bộ GitHub">
    <div className="repository-sync-summary"><strong>{pending ? 'Đang kiểm tra phiên bản trên GitHub…' : latest && prepared !== latest ? 'Repo có phiên bản chưa được đọc' : 'Thông tin phiên bản repo'}</strong>
      <span>{repo ? `Nhánh ${repo.default_branch} · ${latest ? latest.slice(0, 10) : 'Repo chưa có commit'}` : 'Chưa có thông tin phiên bản từ GitHub'}</span>
      <small>Kiểm tra thành công: {date(status.last_success_at)}</small></div>
    <div className="repository-sync-actions"><button type="button" disabled={status.paused || value.busy || pending || seconds > 0} onClick={() => void value.check()}>{value.busy || pending ? 'Đang kiểm tra…' : seconds > 0 ? `Kiểm tra lại sau ${seconds}s` : 'Kiểm tra phiên bản mới'}</button>
      {latest && prepared !== latest && <button type="button" className="primary-button" disabled={status.paused || value.reading || reading || params.has('artifact_commit')} onClick={() => void read()}>{value.reading || reading ? 'Đang đọc mã nguồn…' : 'Đọc phiên bản mới'}</button>}</div>
    {(value.error || code) && <p role="status">{value.error || errors[code ?? ''] || 'Lần kiểm tra gần nhất chưa hoàn tất. Dữ liệu đã lưu vẫn mở được.'}{status.retry_at && ` Có thể thử lại sau ${date(status.retry_at)}.`}</p>}
    {status.paused ? <p>Dự án đã lưu trữ: không tạo lượt kiểm tra hoặc đọc mã mới.</p> : <small>{status.automatic ? `Tự kiểm tra khoảng 10 phút/lần. Lịch tiếp theo: ${date(status.next_check_at)}.` : status.token_configured ? 'Kiểm tra định kỳ đang tắt trong cấu hình backend.' : 'Chưa có GitHub token ở backend; kiểm tra định kỳ chưa bật.'} Kiểm tra phiên bản không gọi AI.</small>}
    {status.automatic && status.worker_available === false && <small>Chưa nhận heartbeat gần đây từ worker. Bạn vẫn có thể kiểm tra thủ công và mở dữ liệu đã lưu.</small>}
    {readJob && <p role="status">{readJob.phase} · {readJob.processed}/{readJob.total} {readJob.phase.includes('AI') ? 'gói' : 'file'}{readJob.status === 'partial' ? ' · Chưa phân tích hết dự án' : ''}</p>}
    <details><summary>Chi tiết phiên bản</summary><p>Commit mới nhất đã kiểm tra: <code>{latest ?? 'Chưa xác định'}</code></p><p>Dữ liệu mã nguồn đã đọc: <code>{prepared ?? 'Chưa đọc phiên bản mới nhất'}</code></p><p>Kiến trúc AI giữ nguyên phiên bản cho đến khi bạn chủ động cập nhật và đồng ý dữ liệu gửi.</p>{code && <code>{code}</code>}</details>
  </section>
}
