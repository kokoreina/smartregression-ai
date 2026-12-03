import { useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import type { components } from '../../types/generated'
import { productRequest, productDownload } from '../auth/authClient'
import { FormNotice } from '../auth/AuthViews'
import { RepositoryResult } from '../repositories/RepositoryAnalysis'
import { analysisValue } from '../repositories/repositoryClient'
import { RunAi } from './RunAi'
import { CommitPicker } from '../explorer/diagrams/CommitPicker'

type Run = components['schemas']['WebRun']
type Page = components['schemas']['RunPage']
type Saved = components['schemas']['SavedRunReport']
type Overview = components['schemas']['RepositoryOverview']
const states: Record<string, string> = { queued: 'Đang chờ', running: 'Đang phân tích', completed: 'Đã kết thúc phân tích', failed: 'Phân tích lỗi', interrupted: 'Bị gián đoạn' }

async function download(saved: Saved) {
  const blob = await productDownload(`/projects/${saved.run.project_id}/runs/${saved.run.id}/export`)
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a'); link.href = url; link.download = `smartregression-${saved.run.id}.json`; link.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export function ProjectRuns({ projectId, archived }: { projectId: string; archived: boolean }) {
  const [repositoryJobs, setRepositoryJobs] = useState<components['schemas']['RepositoryJob'][]>([])
  const [jobCursor, setJobCursor] = useState<string | null>(null)
  const [runs, setRuns] = useState<Run[]>([])
  const [base, setBase] = useState('')
  const [target, setTarget] = useState('')
  const [overview, setOverview] = useState<Overview | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')
  const [cursor, setCursor] = useState<string | null>(null)
  const initialized = useRef(false)
  const inFlight = useRef(false)
  const request = useRef<{ key: string; base: string; target: string } | null>(null)
  useEffect(() => {
    let cancelled = false
    async function refresh() {
      try {
        const result = await productRequest<Page>(`/projects/${projectId}/runs`)
        const prepared = await productRequest<components['schemas']['RepositoryJobPage']>(`/projects/${projectId}/analysis-jobs`)
        if (!cancelled) {
          setRepositoryJobs(previous => [...prepared.items, ...previous.filter(item => !prepared.items.some(job => job.id === item.id))])
          if (!initialized.current) setJobCursor(prepared.next_cursor ?? null)
          setRuns(old => [...result.items, ...old.filter(run => !result.items.some(item => item.id === run.id))])
          if (!initialized.current) { setCursor(result.next_cursor ?? null); initialized.current = true }
        }
      } catch (cause) { if (!cancelled) setError(cause instanceof Error ? cause.message : 'Không tải được lịch sử.') }
    }
    void refresh()
    const timer = window.setInterval(() => void refresh(), 4000)
    return () => { cancelled = true; window.clearInterval(timer) }
  }, [projectId])

  async function inspect() {
    if (inFlight.current) return
    inFlight.current = true; setBusy(true); setError('')
    try {
      const data = await productRequest<Overview>(`/projects/${projectId}/repository`)
      setOverview(data); setTarget(data.commits[0]?.sha ?? ''); setBase(data.commits[0]?.parents?.[0] ?? '')
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Không đọc được GitHub.') }
    finally { inFlight.current = false; setBusy(false) }
  }

  async function more() {
    if (!cursor || inFlight.current) return
    inFlight.current = true; setBusy(true); setError('')
    try {
      const page = await productRequest<Page>(`/projects/${projectId}/runs?cursor=${encodeURIComponent(cursor)}`)
      setRuns(old => [...old, ...page.items.filter(item => !old.some(run => run.id === item.id))]); setCursor(page.next_cursor ?? null)
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Chưa tải được trang lịch sử.') }
    finally { inFlight.current = false; setBusy(false) }
  }

  async function moreJobs() {
    if (!jobCursor || inFlight.current) return
    inFlight.current = true; setBusy(true)
    try {
      const result = await productRequest<components['schemas']['RepositoryJobPage']>(`/projects/${projectId}/analysis-jobs?cursor=${encodeURIComponent(jobCursor)}`)
      setRepositoryJobs(previous => [...previous, ...result.items.filter(item => !previous.some(old => old.id === item.id))]); setJobCursor(result.next_cursor ?? null)
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Chưa tải được lịch sử.') }
    finally { inFlight.current = false; setBusy(false) }
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault()
    if (inFlight.current) return
    if (!/^[0-9a-f]{40}$/.test(base) || !/^[0-9a-f]{40}$/.test(target) || base === target) { setError('Chọn hai phiên bản khác nhau. Để kiểm tra commit đầu tiên, dùng mục Thay đổi & ảnh hưởng.'); return }
    inFlight.current = true; setBusy(true); setError(''); setNotice('')
    if (!request.current || request.current.base !== base || request.current.target !== target) request.current = { key: crypto.randomUUID(), base, target }
    try {
      const result = await productRequest<Run>(`/projects/${projectId}/runs`, 'POST', { base, target, idempotency_key: request.current.key })
      setRuns(old => [result, ...old.filter(run => run.id !== result.id)])
      setNotice("Yêu cầu đã được lưu. Phân tích tĩnh không gọi trợ lý hoặc chạy test.")
    } catch (cause) { setError(cause instanceof Error ? cause.message : 'Chưa tạo được phân tích.') }
    finally { inFlight.current = false; setBusy(false) }
  }

  return <section className="auth-card activity-card"><div className="page-title-row"><h2>Phân tích và lịch sử</h2><Link to={`/app/projects/${projectId}?section=explorer&mode=dependencies`}>Xem thay đổi & ảnh hưởng →</Link></div>
    <section><h3>Kết quả đọc dự án và ảnh hưởng</h3>{repositoryJobs.length === 0 ? <p>Chưa có yêu cầu đọc dự án hoặc phân tích thay đổi được lưu.</p> : <ul>{repositoryJobs.map(job => <li key={job.id}><Link to={`/app/projects/${projectId}?section=explorer&mode=${job.operation === 'changes' ? 'dependencies' : 'structure'}&commit=${job.commit}${job.operation === 'changes' ? `&job=${job.id}${job.base ? `&base=${job.base}` : ''}` : ''}`}>{job.operation === 'changes' ? 'Thay đổi & ảnh hưởng' : 'Đọc dữ liệu dự án'} · {job.commit.slice(0, 10)}</Link><span>{({ queued: 'Đang chờ', reading: 'Đang đọc', parsing: 'Đang phân tích', summarizing: 'Đang tổng hợp', completed: 'Đã hoàn tất', partial: 'Có kết quả một phần', interrupted: 'Bị gián đoạn', failed: 'Chưa hoàn tất' })[job.status]}</span>{job.created_at && <time dateTime={job.created_at}>{new Date(job.created_at).toLocaleString('vi-VN')}</time>}</li>)}</ul>}{jobCursor && <button type="button" disabled={busy} onClick={() => void moreJobs()}>Tải thêm kết quả</button>}</section><h3>Báo cáo phân tích đã lưu</h3>
    {error && <FormNotice error>{error}</FormNotice>}{notice && <FormNotice>{notice}</FormNotice>}
    {archived ? <p>Dự án đã lưu trữ: bạn vẫn có thể mở báo cáo cũ.</p> : <details><summary>Nâng cao: tạo báo cáo theo định dạng nghiên cứu cũ</summary><p>Dùng mục Thay đổi & ảnh hưởng để kiểm tra một commit. Tùy chọn dưới đây giữ định dạng báo cáo cũ cho đối chiếu.</p><button type="button" disabled={busy} onClick={() => void inspect()}>Tải danh sách phiên bản</button><form className="project-create" onSubmit={submit} aria-busy={busy}>
      <CommitPicker label="Phiên bản trước" value={base} commits={overview?.commits ?? []} onChange={value => { setBase(value); request.current = null }} disabled={busy} />
      <CommitPicker label="Phiên bản cần kiểm tra" value={target} commits={overview?.commits ?? []} onChange={value => { setTarget(value); request.current = null }} disabled={busy} />
      <p className="field-hint">Kết quả lưu với SHA đầy đủ. Hiện hỗ trợ phân tích tĩnh Python; chưa chạy regression test.</p>
      <button className="primary-button" disabled={busy}>{busy ? 'Đang tiếp nhận…' : 'Phân tích tĩnh và lưu kết quả'}</button>
    </form></details>}
    {runs.length === 0 ? <p>Chưa có phân tích được lưu.</p> : <ul>{runs.map(run => <li key={run.id}><div><Link to={`/app/projects/${projectId}/runs/${run.id}`}>{states[run.status]}</Link><p className="repository-url">{run.base.slice(0, 8)} → {run.target.slice(0, 8)}</p></div><time dateTime={run.started_at}>{new Date(run.started_at).toLocaleString('vi-VN')}</time></li>)}</ul>}{cursor && <button disabled={busy} onClick={() => void more()}>Tải thêm lịch sử</button>}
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
      {saved?.run.id === runId && <><RunAi key={runId} projectId={saved.run.project_id} runId={saved.run.id} onResult={narrative => setSaved(current => current ? { ...current, payload: { ...current.payload, narrative } } : null)} />
        <RepositoryResult result={analysisValue(saved.payload)} headingRef={heading} saved onDownload={() => { void download(saved).catch(cause => setError(cause instanceof Error ? cause.message : 'Không xuất được báo cáo.')) }} /></>}
    </>}
  </section>
}
