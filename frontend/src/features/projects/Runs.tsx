import { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import type { components } from '../../types/generated'
import { productRequest } from '../auth/authClient'
import { FormNotice } from '../auth/AuthViews'
import { RepositoryResult } from '../repositories/RepositoryAnalysis'
import { analysisValue } from '../repositories/repositoryClient'
import { RunAi } from './RunAi'

type Run = components['schemas']['WebRun']
type Saved = components['schemas']['SavedRunReport']
const states: Record<string, string> = { queued: 'Đang chờ', running: 'Đang phân tích', completed: 'Đã kết thúc phân tích', failed: 'Phân tích lỗi', interrupted: 'Bị gián đoạn' }

export function ProjectRuns({ projectId }: { projectId: string; archived?: boolean }) {
  const [repositoryJobs, setRepositoryJobs] = useState<components['schemas']['RepositoryJob'][]>([])
  const [jobCursor, setJobCursor] = useState<string | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const initialized = useRef(false)
  const inFlight = useRef(false)
  useEffect(() => {
    let cancelled = false
    async function refresh() {
      try {
        const prepared = await productRequest<components['schemas']['RepositoryJobPage']>(`/projects/${projectId}/analysis-jobs`)
        if (!cancelled) {
          setRepositoryJobs(previous => [...prepared.items, ...previous.filter(item => !prepared.items.some(job => job.id === item.id))])
          if (!initialized.current) { setJobCursor(prepared.next_cursor ?? null); initialized.current = true }
        }
      } catch (cause) { if (!cancelled) setError(cause instanceof Error ? cause.message : 'Không tải được lịch sử.') }
    }
    void refresh()
    const timer = window.setInterval(() => void refresh(), 4000)
    return () => { cancelled = true; window.clearInterval(timer) }
  }, [projectId])

  async function moreJobs() {
    if (!jobCursor || inFlight.current) return
    inFlight.current = true; setBusy(true)
    try {
      const result = await productRequest<components['schemas']['RepositoryJobPage']>(`/projects/${projectId}/analysis-jobs?cursor=${encodeURIComponent(jobCursor)}`)
      setRepositoryJobs(previous => [...previous, ...result.items.filter(item => !previous.some(old => old.id === item.id))]); setJobCursor(result.next_cursor ?? null)
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Chưa tải được lịch sử.') }
    finally { inFlight.current = false; setBusy(false) }
  }

  return <section className="auth-card activity-card"><div className="page-title-row"><h2>Lịch sử phân tích</h2><Link to={`/app/projects/${projectId}?section=explorer&mode=dependencies`}>Xem thay đổi & ảnh hưởng →</Link></div>
    {error && <FormNotice error>{error}</FormNotice>}
    <section><h3>Kết quả đọc dự án và ảnh hưởng</h3>{repositoryJobs.length === 0 ? <p>Chưa có yêu cầu đọc dự án hoặc phân tích thay đổi được lưu.</p> : <ul>{repositoryJobs.map(job => <li key={job.id}><Link to={`/app/projects/${projectId}?section=explorer&mode=${job.operation === 'changes' ? 'dependencies' : 'structure'}&commit=${job.commit}${job.operation === 'changes' ? `&job=${job.id}${job.base ? `&base=${job.base}` : ''}` : ''}`}>{job.operation === 'changes' ? 'Thay đổi & ảnh hưởng' : 'Đọc dữ liệu dự án'} · {job.commit.slice(0, 10)}</Link><span>{({ queued: 'Đang chờ', reading: 'Đang đọc', parsing: 'Đang phân tích', summarizing: 'Đang tổng hợp', completed: 'Đã hoàn tất', partial: 'Có kết quả một phần', interrupted: 'Bị gián đoạn', failed: 'Chưa hoàn tất' })[job.status]}</span>{job.created_at && <time dateTime={job.created_at}>{new Date(job.created_at).toLocaleString('vi-VN')}</time>}</li>)}</ul>}{jobCursor && <button type="button" disabled={busy} onClick={() => void moreJobs()}>Tải thêm kết quả</button>}</section>
  </section>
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
      } catch (cause) { if (!cancelled) setError(cause instanceof Error ? cause.message : 'Không mở được báo cáo.') }
    }
    void read()
    return () => { cancelled = true; window.clearTimeout(timer) }
  }, [projectId, runId])
  return <section><Link to={`/app/projects/${projectId}`}>← Về dự án</Link><h1>Chi tiết phân tích</h1>
    {error && <FormNotice error>{error}</FormNotice>}
    {!run || run.id !== runId ? !error && <p role="status">Đang đọc kết quả đã lưu…</p> : <><p role="status">{states[run.status]}</p><p className="repository-url">{run.base} → {run.target}</p>
      <Link className="text-link" to={`/app/projects/${projectId}/explorer?commit=${run.target}`}>Xem cấu trúc tại phiên bản đã phân tích →</Link>
      {run.error_code && <FormNotice error>Phân tích chưa hoàn tất: {run.error_code}. Hệ thống không tự gọi lại.</FormNotice>}
      {saved?.run.id === runId && <><RepositoryResult result={analysisValue(saved.payload)} headingRef={heading} saved />
        <RunAi key={runId} projectId={saved.run.project_id} runId={saved.run.id} onResult={narrative => setSaved(current => current ? { ...current, payload: { ...current.payload, narrative } } : null)} /></>}
    </>}
  </section>
}
