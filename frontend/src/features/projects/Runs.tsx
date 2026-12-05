import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import type { components } from '../../types/generated'
import { productRequest } from '../auth/authClient'
import { FormNotice } from '../auth/AuthViews'
import { RepositoryResult } from '../repositories/RepositoryAnalysis'
import { analysisValue } from '../repositories/repositoryClient'
import { RunAi } from './RunAi'
import './runs.css'

type Run = components['schemas']['WebRun']
type Saved = components['schemas']['SavedRunReport']
type RepoJob = components['schemas']['RepositoryJob']

const states: Record<string, string> = {
  queued: 'Đang chờ',
  running: 'Đang phân tích',
  completed: 'Đã kết thúc phân tích',
  failed: 'Phân tích lỗi',
  interrupted: 'Bị gián đoạn',
}

const ACTIVE_STATUSES = new Set<RepoJob['status']>(['queued', 'reading', 'parsing', 'summarizing'])

type StatusFilter = 'all' | 'completed' | 'partial' | 'running' | 'failed'

function isRunningStatus(status: RepoJob['status']): boolean {
  return ACTIVE_STATUSES.has(status)
}

function statusMeta(status: RepoJob['status']): { label: string; cls: string } {
  if (isRunningStatus(status)) {
    const map: Record<string, string> = {
      queued: 'Đang chờ',
      reading: 'Đang đọc',
      parsing: 'Đang phân tích',
      summarizing: 'Đang tổng hợp',
    }
    return { label: map[status] ?? 'Đang chạy', cls: 'is-running' }
  }
  if (status === 'completed') return { label: 'Hoàn tất', cls: 'is-completed' }
  if (status === 'partial') return { label: 'Một phần', cls: 'is-partial' }
  if (status === 'interrupted') return { label: 'Bị gián đoạn', cls: 'is-partial' }
  return { label: 'Lỗi', cls: 'is-failed' }
}

interface JobInsights {
  subInfo: string
  reason: string
  files: string[]
  extraFilesCount: number
}

function extractJobInsights(job: RepoJob): JobInsights {
  const res = job.result && typeof job.result === 'object' ? job.result : null
  const files: string[] = []
  let changedCount = 0
  let impactedCount = 0
  let limitationText = ''

  if (res) {
    const rawChanges = Array.isArray(res.changes) ? res.changes : []
    const rawImpacted = Array.isArray(res.impacted_files) ? res.impacted_files : []
    const rawLimitations = Array.isArray(res.limitations) ? res.limitations : []

    changedCount = rawChanges.length
    impactedCount = rawImpacted.length

    for (const entry of rawChanges) {
      if (entry && typeof entry === 'object' && 'path' in entry && typeof entry.path === 'string') {
        if (!files.includes(entry.path)) files.push(entry.path)
      }
    }
    for (const entry of rawImpacted) {
      if (entry && typeof entry === 'object' && 'path' in entry && typeof entry.path === 'string') {
        if (!files.includes(entry.path)) files.push(entry.path)
      }
    }
    const firstLim = rawLimitations.find(item => typeof item === 'string' && item.trim().length > 0)
    if (typeof firstLim === 'string') limitationText = firstLim
  }

  const processed = job.processed ?? 0
  const total = job.total ?? 0
  const progressText = total > 0 ? `${processed}/${total} tệp` : ''

  let subInfo = job.phase || ''
  if (isRunningStatus(job.status)) {
    subInfo = [job.phase || 'Đang xử lý', progressText].filter(Boolean).join(' · ')
  } else if (job.operation === 'changes') {
    const parts: string[] = []
    if (changedCount > 0) parts.push(`${changedCount} file đổi`)
    if (impactedCount > 0) parts.push(`${impactedCount} file ảnh hưởng`)
    if (job.base) parts.push(`${job.base.slice(0, 7)} → ${job.commit.slice(0, 7)}`)
    subInfo = parts.length > 0 ? parts.join(' · ') : job.phase || 'Phân tích thay đổi tĩnh AST'
  } else {
    subInfo = progressText
      ? `Đã đọc ${progressText}${job.phase ? ` · ${job.phase}` : ''}`
      : job.phase || 'Đồng bộ cây cú pháp AST'
  }

  let reason = limitationText || job.phase || ''
  if (job.error_code) {
    reason = `Mã lỗi: ${job.error_code}${job.phase ? ` — ${job.phase}` : ''}. Dữ liệu đã đọc trước đó vẫn được giữ.`
  } else if (!reason) {
    reason =
      job.status === 'completed'
        ? 'Đã hoàn tất phân tích tĩnh AST và lưu kết quả theo phiên bản commit.'
        : 'Kết quả chỉ bao phủ một phần dữ liệu có thể phân tích được ở phiên bản này.'
  }

  return {
    subInfo,
    reason,
    files: files.slice(0, 6),
    extraFilesCount: Math.max(0, files.length - 6),
  }
}

function buildPipelineSteps(job: RepoJob): Array<{ label: string; cls: string; glyph: string }> {
  const s = job.status
  const step1 =
    s === 'queued'
      ? { cls: '', glyph: '•' }
      : s === 'reading'
        ? { cls: 'is-active', glyph: '…' }
        : { cls: 'is-done', glyph: '✓' }

  const step2 =
    s === 'queued' || s === 'reading'
      ? { cls: '', glyph: '•' }
      : s === 'parsing'
        ? { cls: 'is-active', glyph: '…' }
        : s === 'failed' && job.phase.toLowerCase().includes('đọc')
          ? { cls: 'is-err', glyph: '×' }
          : { cls: 'is-done', glyph: '✓' }

  const step3 =
    s === 'completed'
      ? { cls: 'is-done', glyph: '✓' }
      : s === 'partial' || s === 'interrupted'
        ? { cls: 'is-warn', glyph: '⚠' }
        : s === 'failed'
          ? { cls: 'is-err', glyph: '×' }
          : s === 'summarizing'
            ? { cls: 'is-active', glyph: '…' }
            : { cls: '', glyph: '•' }

  return [
    { label: '1. Đọc mã nguồn', ...step1 },
    { label: '2. Phân tích AST', ...step2 },
    { label: job.operation === 'changes' ? '3. Tính ảnh hưởng' : '3. Lưu chỉ mục', ...step3 },
  ]
}

function dateGroupLabel(iso: string | null | undefined, nowMs: number): string {
  if (!iso) return 'Không rõ ngày'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return 'Không rõ ngày'
  const today = new Date(nowMs)
  const sameDay = (a: Date, b: Date) =>
    a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate()
  const formatted = `${date.getDate()}/${date.getMonth() + 1}/${date.getFullYear()}`
  if (sameDay(date, today)) return `Hôm nay · ${formatted}`
  const yesterday = new Date(today)
  yesterday.setDate(today.getDate() - 1)
  if (sameDay(date, yesterday)) return `Hôm qua · ${formatted}`
  return formatted
}

function formatClock(iso: string | null | undefined): string {
  if (!iso) return '--:--:--'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return '--:--:--'
  return d.toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false })
}

export function ProjectRuns({
  projectId,
  projectTitle,
  repositorySlug,
  archived = false,
}: {
  projectId: string
  projectTitle?: string
  repositorySlug?: string
  archived?: boolean
}) {
  const [repositoryJobs, setRepositoryJobs] = useState<RepoJob[]>([])
  const [jobCursor, setJobCursor] = useState<string | null>(null)
  const [typeFilter, setTypeFilter] = useState<'all' | 'changes' | 'index'>('all')
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('all')
  const [statusMenuOpen, setStatusMenuOpen] = useState(false)
  const [search, setSearch] = useState('')
  const [expandedId, setExpandedId] = useState<string | null>(null)
  const [copiedId, setCopiedId] = useState<string | null>(null)
  const [resumingId, setResumingId] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const [nowMs, setNowMs] = useState(() => Date.now())

  const initialized = useRef(false)
  const inFlight = useRef(false)
  const searchRef = useRef<HTMLInputElement | null>(null)
  const statusMenuRef = useRef<HTMLDivElement | null>(null)

  useEffect(() => {
    const timer = window.setInterval(() => setNowMs(Date.now()), 60000)
    return () => window.clearInterval(timer)
  }, [])

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      const tag = (document.activeElement?.tagName ?? '').toUpperCase()
      if (event.key === '/' && tag !== 'INPUT' && tag !== 'TEXTAREA') {
        event.preventDefault()
        searchRef.current?.focus()
      } else if (event.key === 'Escape') {
        setStatusMenuOpen(false)
      }
    }
    const onOutside = (event: MouseEvent) => {
      if (statusMenuRef.current && !statusMenuRef.current.contains(event.target as Node)) {
        setStatusMenuOpen(false)
      }
    }
    window.addEventListener('keydown', onKeyDown)
    document.addEventListener('click', onOutside)
    return () => {
      window.removeEventListener('keydown', onKeyDown)
      document.removeEventListener('click', onOutside)
    }
  }, [])

  useEffect(() => {
    let cancelled = false
    async function refresh() {
      try {
        const prepared = await productRequest<components['schemas']['RepositoryJobPage']>(
          `/projects/${projectId}/analysis-jobs`,
        )
        if (!cancelled) {
          setRepositoryJobs(previous => [
            ...prepared.items,
            ...previous.filter(item => !prepared.items.some(job => job.id === item.id)),
          ])
          if (!initialized.current) {
            setJobCursor(prepared.next_cursor ?? null)
            initialized.current = true
          }
          setError('')
        }
      } catch (cause) {
        if (!cancelled) setError(cause instanceof Error ? cause.message : 'Không tải được lịch sử.')
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    void refresh()
    const timer = window.setInterval(() => {
      if (document.visibilityState === 'visible') void refresh()
    }, 4000)
    return () => {
      cancelled = true
      window.clearInterval(timer)
    }
  }, [projectId])

  async function moreJobs() {
    if (!jobCursor || inFlight.current) return
    inFlight.current = true
    setBusy(true)
    try {
      const result = await productRequest<components['schemas']['RepositoryJobPage']>(
        `/projects/${projectId}/analysis-jobs?cursor=${encodeURIComponent(jobCursor)}`,
      )
      setRepositoryJobs(previous => [
        ...previous,
        ...result.items.filter(item => !previous.some(old => old.id === item.id)),
      ])
      setJobCursor(result.next_cursor ?? null)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Chưa tải được lịch sử.')
    } finally {
      inFlight.current = false
      setBusy(false)
    }
  }

  async function resumeJob(job: RepoJob) {
    if (archived || resumingId) return
    setResumingId(job.id)
    setError('')
    setNotice('')
    try {
      const resumed = await productRequest<RepoJob>(`/projects/${projectId}/analysis-jobs/${job.id}/resume`, 'POST', {})
      setRepositoryJobs(prev => prev.map(item => (item.id === resumed.id ? resumed : item)))
      setNotice(`Đã tiếp tục tác vụ cho commit #${job.commit.slice(0, 7)}.`)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Không thể tiếp tục tác vụ này.')
    } finally {
      setResumingId(null)
    }
  }

  function copyCommit(event: React.MouseEvent, job: RepoJob) {
    event.stopPropagation()
    if (typeof navigator !== 'undefined' && navigator.clipboard) {
      void navigator.clipboard.writeText(job.commit).catch(() => {})
    }
    setCopiedId(job.id)
    window.setTimeout(() => {
      setCopiedId(prev => (prev === job.id ? null : prev))
    }, 1500)
  }

  function trackSpotlight(event: React.MouseEvent<HTMLDivElement>) {
    const rect = event.currentTarget.getBoundingClientRect()
    event.currentTarget.style.setProperty('--mx', `${event.clientX - rect.left}px`)
    event.currentTarget.style.setProperty('--my', `${event.clientY - rect.top}px`)
  }

  const counts = useMemo(() => {
    let changes = 0
    let index = 0
    for (const j of repositoryJobs) {
      if (j.operation === 'changes') changes += 1
      else index += 1
    }
    return { all: repositoryJobs.length, changes, index }
  }, [repositoryJobs])

  const groupedJobs = useMemo(() => {
    const q = search.trim().toLowerCase()
    const filtered = repositoryJobs.filter(job => {
      if (typeFilter !== 'all' && job.operation !== typeFilter) return false
      if (statusFilter === 'completed' && job.status !== 'completed') return false
      if (statusFilter === 'partial' && job.status !== 'partial') return false
      if (statusFilter === 'running' && !isRunningStatus(job.status)) return false
      if (statusFilter === 'failed' && job.status !== 'failed' && job.status !== 'interrupted') return false
      if (q) {
        const insights = extractJobInsights(job)
        const hay = `${job.commit} ${job.base ?? ''} ${job.phase} ${job.error_code ?? ''} ${insights.subInfo} ${insights.files.join(' ')}`.toLowerCase()
        if (!hay.includes(q)) return false
      }
      return true
    })

    const groups: Array<{ label: string; items: RepoJob[] }> = []
    for (const job of filtered) {
      const label = dateGroupLabel(job.created_at, nowMs)
      let group = groups.find(g => g.label === label)
      if (!group) {
        group = { label, items: [] }
        groups.push(group)
      }
      group.items.push(job)
    }
    return groups
  }, [repositoryJobs, typeFilter, statusFilter, search, nowMs])

  const statusFilterMeta: Record<StatusFilter, { label: string; dot: string }> = {
    all: { label: 'Mọi trạng thái', dot: 'is-neutral' },
    completed: { label: 'Hoàn tất', dot: 'is-ok' },
    partial: { label: 'Một phần', dot: 'is-warn' },
    running: { label: 'Đang chạy', dot: 'is-ok' },
    failed: { label: 'Lỗi / Dừng', dot: 'is-err' },
  }

  return (
    <section className="sr-runs-shell" aria-label="Lịch sử phân tích">
      {projectTitle && (
        <div className="sr-runs-context-bar">
          <div className="sr-runs-context-left">
            <span className="sr-runs-project-badge">
              <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.93a2 2 0 0 1-1.66-.9l-.82-1.2A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13c0 1.1.9 2 2 2Z" />
              </svg>
              <strong>{projectTitle}</strong>
            </span>
            {repositorySlug && <code className="sr-runs-repo-slug">{repositorySlug}</code>}
          </div>
          <span className="sr-runs-context-count">{counts.all} lượt phân tích đã lưu</span>
        </div>
      )}

      {/* Compact Single-Row Toolbar */}
      <div className="sr-runs-toolbar">
        <div className="sr-runs-toolbar-left">
          <div className="sr-runs-seg" role="group" aria-label="Lọc theo loại phân tích">
            {([
              ['all', 'Tất cả', counts.all],
              ['changes', 'Ảnh hưởng', counts.changes],
              ['index', 'Đọc dữ liệu', counts.index],
            ] as const).map(([key, label, count]) => (
              <button
                key={key}
                type="button"
                className={`sr-runs-seg-btn${typeFilter === key ? ' is-active' : ''}`}
                aria-pressed={typeFilter === key}
                onClick={() => setTypeFilter(key)}
              >
                <span>{label}</span>
                <span className="sr-runs-seg-count">{count}</span>
              </button>
            ))}
          </div>

          <div className="sr-runs-status-wrap" ref={statusMenuRef}>
            <button
              type="button"
              className="sr-runs-status-btn"
              aria-haspopup="menu"
              aria-expanded={statusMenuOpen}
              onClick={() => setStatusMenuOpen(open => !open)}
            >
              <span className={`sr-status-dot ${statusFilterMeta[statusFilter].dot}`} />
              <span>{statusFilterMeta[statusFilter].label}</span>
              <span aria-hidden="true">▾</span>
            </button>

            {statusMenuOpen && (
              <div className="sr-runs-status-menu" role="menu">
                {(['all', 'completed', 'partial', 'running', 'failed'] as const).map(key => (
                  <button
                    key={key}
                    type="button"
                    role="menuitem"
                    className={statusFilter === key ? 'is-active' : ''}
                    onClick={() => {
                      setStatusFilter(key)
                      setStatusMenuOpen(false)
                    }}
                  >
                    <span className={`sr-status-dot ${statusFilterMeta[key].dot}`} />
                    <span>{statusFilterMeta[key].label}</span>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>

        <div className="sr-runs-toolbar-right">
          <div className="sr-runs-search">
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <circle cx="11" cy="11" r="8" />
              <path d="m21 21-4.3-4.3" />
            </svg>
            <input
              ref={searchRef}
              type="text"
              aria-label="Tìm theo mã commit hoặc tệp"
              value={search}
              onChange={e => setSearch(e.target.value)}
              placeholder="Tìm mã commit, file..."
            />
            <kbd aria-hidden="true">/</kbd>
          </div>

          <Link className="sr-runs-cta" to={`/app/projects/${projectId}?section=explorer&mode=dependencies`}>
            <span>Thay đổi &amp; ảnh hưởng →</span>
          </Link>
        </div>
      </div>

      {error && <FormNotice error>{error}</FormNotice>}
      {notice && <FormNotice>{notice}</FormNotice>}

      {loading && repositoryJobs.length === 0 ? (
        <div className="sr-runs-empty" role="status">
          <strong>Đang tải lịch sử phân tích…</strong>
        </div>
      ) : groupedJobs.length === 0 ? (
        <div className="sr-runs-empty">
          <strong>
            {repositoryJobs.length === 0
              ? 'Chưa có lượt phân tích nào được lưu.'
              : 'Không tìm thấy lượt phân tích nào phù hợp.'}
          </strong>
          <p>
            {repositoryJobs.length === 0
              ? 'Mở tab Cấu trúc hoặc Thay đổi & ảnh hưởng để bắt đầu đọc dữ liệu dự án.'
              : 'Thử đổi từ khóa tìm kiếm hoặc đặt lại bộ lọc trạng thái.'}
          </p>
        </div>
      ) : (
        <div className="sr-runs-groups">
          {groupedJobs.map(group => (
            <div className="sr-runs-group" key={group.label}>
              <div className="sr-runs-group-head">
                <span>{group.label}</span>
                <span className="sr-runs-group-count">({group.items.length})</span>
              </div>

              <div className="sr-runs-card">
                {group.items.map(job => {
                  const isExpanded = expandedId === job.id
                  const isRunning = isRunningStatus(job.status)
                  const st = statusMeta(job.status)
                  const insights = extractJobInsights(job)
                  const steps = buildPipelineSteps(job)
                  const detailHref = `/app/projects/${projectId}?section=explorer&mode=${job.operation === 'changes' ? 'dependencies' : 'structure'}&commit=${job.commit}${job.operation === 'changes' ? `&job=${job.id}${job.base ? `&base=${job.base}` : ''}` : ''}`
                  const canResume = !archived && (job.status === 'failed' || job.status === 'interrupted')
                  const copied = copiedId === job.id
                  const total = job.total ?? 0
                  const processed = job.processed ?? 0

                  return (
                    <div className={`sr-run-item${isExpanded ? ' is-expanded' : ''}`} key={job.id}>
                      {isRunning && (
                        <div className="sr-run-shimmer" aria-hidden="true">
                          <div className="sr-run-shimmer-beam" />
                        </div>
                      )}

                      <div
                        className="sr-run-row"
                        role="button"
                        tabIndex={0}
                        aria-expanded={isExpanded}
                        onMouseMove={trackSpotlight}
                        onClick={() => setExpandedId(prev => (prev === job.id ? null : job.id))}
                        onKeyDown={e => {
                          if (e.key === 'Enter' || e.key === ' ') {
                            e.preventDefault()
                            setExpandedId(prev => (prev === job.id ? null : job.id))
                          }
                        }}
                      >
                        <span className="sr-run-accent" aria-hidden="true" />

                        {/* Col 1: Type Icon + Title + Real Subinfo */}
                        <div className="sr-run-col-main">
                          <span
                            className={`sr-run-type-ico${
                              isRunning
                                ? ' is-running'
                                : job.status === 'failed'
                                  ? ' is-failed'
                                  : job.operation === 'changes'
                                    ? ' is-impact'
                                    : ''
                            }`}
                            aria-hidden="true"
                          >
                            {isRunning ? (
                              <svg className="sr-spin" width="15" height="15" viewBox="0 0 24 24" fill="none">
                                <circle opacity="0.25" cx="12" cy="12" r="9" stroke="currentColor" strokeWidth="2.2" />
                                <path fill="currentColor" d="M12 3a9 9 0 0 1 9 9h-2.2a6.8 6.8 0 0 0-6.8-6.8V3z" />
                              </svg>
                            ) : job.operation === 'changes' ? (
                              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
                                <circle cx="18" cy="18" r="3" />
                                <circle cx="6" cy="6" r="3" />
                                <path d="M13 6h3a2 2 0 0 1 2 2v7" />
                                <line x1="6" y1="9" x2="6" y2="21" />
                              </svg>
                            ) : (
                              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                                <ellipse cx="12" cy="5" rx="9" ry="3" />
                                <path d="M3 5v14a9 3 0 0 0 18 0V5" />
                                <path d="M3 12a9 3 0 0 0 18 0" />
                              </svg>
                            )}
                          </span>

                          <div className="sr-run-title-wrap">
                            <div className="sr-run-title-line">
                              <span className="sr-run-title">
                                {job.operation === 'changes' ? 'Thay đổi & ảnh hưởng' : 'Đọc dữ liệu dự án'}
                              </span>
                              {projectTitle && <span className="sr-run-proj-tag">{projectTitle}</span>}
                            </div>
                            <span className={`sr-run-sub${isRunning ? ' is-running' : ''}`}>
                              {insights.subInfo}
                            </span>
                          </div>
                        </div>

                        {/* Col 2: Commit Hash Pill (1-click copy) */}
                        <div>
                          <button
                            type="button"
                            className={`sr-commit-pill${copied ? ' is-copied' : ''}`}
                            title={`Sao chép mã commit đầy đủ (${job.commit})`}
                            onClick={e => copyCommit(e, job)}
                          >
                            {copied ? (
                              <span>✓ Đã chép</span>
                            ) : (
                              <>
                                <span className="sr-commit-hash-prefix">#</span>
                                <span>{job.commit.slice(0, 7)}</span>
                                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                                  <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
                                  <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
                                </svg>
                              </>
                            )}
                          </button>
                        </div>

                        {/* Col 3: Status Pill */}
                        <div>
                          <span className={`sr-run-status ${st.cls}`}>
                            <span className="sr-status-dot" />
                            <span>{st.label}</span>
                          </span>
                        </div>

                        {/* Col 4: Timestamp + Progress + Chevron */}
                        <div className="sr-run-col-time">
                          <div className="sr-run-time-stack">
                            <time className="sr-run-clock" dateTime={job.created_at ?? undefined}>
                              {formatClock(job.created_at)}
                            </time>
                            <span className="sr-run-metric">
                              {total > 0 ? `${processed}/${total} tệp` : job.base ? `← ${job.base.slice(0, 7)}` : 'AST tĩnh'}
                            </span>
                          </div>
                          <svg className="sr-run-chevron" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                            <path d="m9 18 6-6-6-6" />
                          </svg>
                        </div>
                      </div>

                      {/* Smooth Accordion Expand */}
                      <div className="sr-run-accordion">
                        <div className="sr-run-accordion-inner">
                          <div className="sr-run-detail">
                            <div>
                              <div className="sr-run-detail-label">Tiến trình thực thi</div>
                              <div className="sr-run-pipeline">
                                {steps.map((step, idx) => (
                                  <div key={step.label} style={{ display: 'contents' }}>
                                    <span className={`sr-pipe-step ${step.cls}`}>
                                      <span>{step.label}</span>
                                      <span>{step.glyph}</span>
                                    </span>
                                    {idx < steps.length - 1 && <span className="sr-pipe-line" aria-hidden="true" />}
                                  </div>
                                ))}
                              </div>
                            </div>

                            <div
                              className={`sr-run-callout ${
                                job.status === 'completed'
                                  ? 'is-ok'
                                  : job.status === 'failed'
                                    ? 'is-err'
                                    : 'is-warn'
                              }`}
                            >
                              <span aria-hidden="true">
                                {job.status === 'completed' ? '✓' : job.status === 'failed' ? '×' : '⚠'}
                              </span>
                              <span>{insights.reason}</span>
                            </div>

                            <div className="sr-run-detail-footer">
                              <div className="sr-run-files">
                                {insights.files.length > 0 ? (
                                  <>
                                    <span className="sr-run-files-lbl">Tệp liên quan:</span>
                                    {insights.files.map(filePath => (
                                      <code className="sr-run-file-chip" key={filePath}>
                                        {filePath}
                                      </code>
                                    ))}
                                    {insights.extraFilesCount > 0 && (
                                      <span className="sr-run-files-lbl">+{insights.extraFilesCount} tệp khác</span>
                                    )}
                                  </>
                                ) : (
                                  <span className="sr-run-files-lbl">
                                    Commit đầy đủ: <code>{job.commit.slice(0, 12)}</code>
                                  </span>
                                )}
                              </div>

                              <div className="sr-run-detail-actions">
                                {canResume && (
                                  <button
                                    type="button"
                                    className="sr-run-resume-btn"
                                    disabled={resumingId === job.id}
                                    onClick={() => void resumeJob(job)}
                                  >
                                    {resumingId === job.id ? 'Đang tiếp tục…' : 'Tiếp tục chạy'}
                                  </button>
                                )}
                                <Link className="sr-run-open-btn" to={detailHref}>
                                  Mở báo cáo chi tiết →
                                </Link>
                              </div>
                            </div>
                          </div>
                        </div>
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>
          ))}
        </div>
      )}

      {jobCursor && (
        <div className="sr-runs-more">
          <button type="button" className="sr-ui-btn" disabled={busy} onClick={() => void moreJobs()}>
            {busy ? 'Đang tải…' : 'Tải thêm kết quả'}
          </button>
        </div>
      )}
    </section>
  )
}

export function RunDetail() {
  const { projectId, runId } = useParams()
  const [run, setRun] = useState<Run | null>(null)
  const [saved, setSaved] = useState<Saved | null>(null)
  const [error, setError] = useState('')
  const heading = useRef<HTMLHeadingElement>(null)
  useEffect(() => {
    let cancelled = false
    let timer: number | undefined
    async function read() {
      try {
        const value = await productRequest<Run>(`/projects/${projectId}/runs/${runId}`)
        if (cancelled) return
        setRun(value)
        if (value.report_available) {
          const report = await productRequest<Saved>(`/projects/${projectId}/runs/${runId}/report`)
          analysisValue(report.payload)
          if (!cancelled) setSaved(report)
        }
        if (['queued', 'running'].includes(value.status) && !cancelled) timer = window.setTimeout(() => void read(), 2000)
      } catch (cause) {
        if (!cancelled) setError(cause instanceof Error ? cause.message : 'Không mở được báo cáo.')
      }
    }
    void read()
    return () => {
      cancelled = true
      window.clearTimeout(timer)
    }
  }, [projectId, runId])
  return (
    <section>
      <Link to={`/app/projects/${projectId}`}>← Về dự án</Link>
      <h1>Chi tiết phân tích</h1>
      {error && <FormNotice error>{error}</FormNotice>}
      {!run || run.id !== runId ? (
        !error && <p role="status">Đang đọc kết quả đã lưu…</p>
      ) : (
        <>
          <p role="status">{states[run.status]}</p>
          <p className="repository-url">
            {run.base} → {run.target}
          </p>
          <Link className="text-link" to={`/app/projects/${projectId}/explorer?commit=${run.target}`}>
            Xem cấu trúc tại phiên bản đã phân tích →
          </Link>
          {run.error_code && (
            <FormNotice error>Phân tích chưa hoàn tất: {run.error_code}. Hệ thống không tự gọi lại.</FormNotice>
          )}
          {saved?.run.id === runId && (
            <>
              <RepositoryResult result={analysisValue(saved.payload)} headingRef={heading} saved />
              <RunAi
                key={runId}
                projectId={saved.run.project_id}
                runId={saved.run.id}
                onResult={narrative =>
                  setSaved(current => (current ? { ...current, payload: { ...current.payload, narrative } } : null))
                }
              />
            </>
          )}
        </>
      )}
    </section>
  )
}
