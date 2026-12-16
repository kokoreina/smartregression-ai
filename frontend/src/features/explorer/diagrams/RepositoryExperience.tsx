import { progressLabel } from '../../../content/presentation'
import { SystemArchitecture } from './SystemArchitecture'
import { RepositorySyncBanner } from '../../projects/RepositorySync'
import { useRepositorySync } from '../../projects/repositorySyncContext'
import { useEffect, useRef, useState, useMemo } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import type { components } from '../../../types/generated'
import { productRequest } from '../../auth/authClient'
import { FormNotice } from '../../auth/AuthViews'
import { LegacyDiagramWorkspace } from './DiagramWorkspace'
import { CommitPicker } from './CommitPicker'
import { ChangeCompareBar } from './ChangeCompareBar'
import { FocusedImpactDiagram } from './FocusedImpactDiagram'
import {
  ServiceImpactOverview,
  type CommitServiceImpactOverview,
  type ServiceDeepAiExplanation,
} from './ServiceImpactOverview'
import { DiagramCanvas, type DiagramFlow } from './DiagramCanvas'
import { readDiagram } from './types'
import { exportDiagram, diagramSvg } from './exportDiagram'
import './repositoryExperience.css'
import { DirectoryBrowser } from './DirectoryBrowser'
import { ImpactInspector, type ImpactAiExplanation, type ImpactDetail } from './ImpactInspector'
import { notifyRefresh } from '../../projects/notificationEvents'

type Job = components['schemas']['RepositoryJob']
type Overview = components['schemas']['RepositoryOverview']
type PullRequest = components['schemas']['RepositoryPullRequest']
type Artifact = components['schemas']['ArchitectureArtifact']
type Architecture = components['schemas']['ArchitectureView']
type Preview = components['schemas']['ArchitecturePreview']
type AiJob = components['schemas']['AiJob']
type Impact = components['schemas']['CommitImpact']
type CachedImpact = components['schemas']['CachedCommitImpactView']
type TeamImpactStatus = components['schemas']['CommitImpactTeamStatus']
type ImpactAckView = components['schemas']['ImpactAckView']
type Proof = components['schemas']['GraphEvidence']
type Source = components['schemas']['SourceRange']
const terminal = (job: Job) => ['completed', 'partial', 'failed', 'interrupted'].includes(job.status)
const explain = (error: unknown) => error instanceof Error ? error.message : 'Chưa kết nối được. Dữ liệu đã lưu vẫn được giữ.'
const noop = () => undefined
const sections = [{ id: 'architecture', title: 'Kiến trúc', help: 'Dự án hoạt động như thế nào?' }, { id: 'structure', title: 'Cấu trúc', help: 'Tìm thư mục và file' }, { id: 'dependencies', title: 'Thay đổi & ảnh hưởng', help: 'Commit này tác động tới đâu?' }]

function JobProgress({ project, value, onFinish, onUpdate }: { project: string; value: Job; onFinish: (job: Job) => void; onUpdate?: (job: Job) => void }) {
  const [job, setJob] = useState(value)
  const [error, setError] = useState('')
  const [epoch, setEpoch] = useState(0)
  const [resumeBusy, setResumeBusy] = useState(false)
  const resumeFlight = useRef(false)
  const reported = useRef('')
  const callback = useRef(onFinish)
  const updateCb = useRef(onUpdate)
  useEffect(() => { callback.current = onFinish }, [onFinish])
  useEffect(() => { updateCb.current = onUpdate }, [onUpdate])
  useEffect(() => {
    let alive = true, busy = false
    async function poll() {
      if (busy) return
      busy = true
      try {
        const result = await productRequest<Job>(`/projects/${project}/analysis-jobs/${value.id}`)
        if (!alive) return
        setJob(result); setError('')
        updateCb.current?.(result)
        if (terminal(result)) { window.clearInterval(timer); if (reported.current !== `${result.id}:${result.status}`) { reported.current = `${result.id}:${result.status}`; callback.current(result) } }
      } catch (cause) { if (alive) setError(explain(cause)) }
      finally { busy = false }
    }
    const timer = window.setInterval(() => void poll(), 3000); void poll()
    return () => { alive = false; window.clearInterval(timer) }
  }, [project, value.id, epoch])
  async function resume() {
    if (resumeFlight.current) return
    resumeFlight.current = true; setResumeBusy(true)
    try { const result = await productRequest<Job>(`/projects/${project}/analysis-jobs/${job.id}/resume`, 'POST', {}); setJob(result); updateCb.current?.(result); setError(''); reported.current = ''; setEpoch(v => v + 1) }
    catch (cause) { setError(explain(cause)) }
    finally { resumeFlight.current = false; setResumeBusy(false) }
  }
  return <section className="repo-progress" aria-label="Tiến độ đọc dự án"><div><strong>{progressLabel(job.status, job.phase)}</strong><span>{job.total ? `${job.processed}/${job.total} file` : 'Đang xác định dữ liệu cần đọc'}</span></div>
    {job.total ? <progress max={job.total} value={job.processed} aria-label="Số file đã đọc" /> : <progress aria-label="Đang đọc thông tin dự án" />}
    <p>Bạn có thể rời trang rồi quay lại. Hệ thống giữ lại các file đã đọc.</p>
    {job.status === 'partial' && <p>Đã có kết quả, nhưng chưa phân tích được mọi phần của dự án.</p>}
    {['failed', 'interrupted'].includes(job.status) && <FormNotice error>Chưa đọc xong dự án. Dữ liệu đã xử lý được giữ lại. <button type="button" disabled={resumeBusy} onClick={() => void resume()}>{resumeBusy ? 'Đang tiếp tục…' : 'Tiếp tục đọc'}</button><details><summary>Chi tiết lỗi</summary><code>{job.error_code}</code></details></FormNotice>}
    {error && <FormNotice error>{error}</FormNotice>}
  </section>
}

function ReadEvidence({ project, evidence, architecture = false }: { project: string; evidence: Proof; architecture?: boolean }) {
  const [source, setSource] = useState<Source | null>(null), [error, setError] = useState(''), [busy, setBusy] = useState(false)
  async function read() {
    setBusy(true); setError('')
    try {
      const start = evidence.line_start ?? 1, end = Math.min(evidence.line_end ?? start + 60, start + 99)
      const location = architecture ? `/projects/${project}/architecture/source?commit=${evidence.commit}&` : `/projects/${project}/snapshots/${evidence.commit}/source?`
      const result = await productRequest<Source>(`${location}path=${encodeURIComponent(evidence.path)}&start=${start}&end=${end}`)
      if (result.commit !== evidence.commit || result.path !== evidence.path) throw new Error('Bằng chứng không khớp phiên bản đang xem.')
      setSource(result)
    } catch (cause) { setError(explain(cause)) } finally { setBusy(false) }
  }
  return <div className="repo-evidence"><code>{evidence.path}</code><small>Phiên bản {evidence.commit.slice(0, 10)} · dòng {evidence.line_start ?? 1}–{evidence.line_end ?? '?'}</small><button type="button" disabled={busy} onClick={() => void read()}>{busy ? 'Đang mở…' : 'Mở bằng chứng'}</button>{source && <pre tabIndex={0}>{source.content}</pre>}{error && <FormNotice error>{error}</FormNotice>}</div>
}

function SemanticDiagram({ project, artifact }: { project: string; artifact: Artifact }) {
  const doc = useMemo(() => readDiagram(artifact.diagram, artifact.commit, 'architecture'), [artifact])
  const [selected, setSelected] = useState(''), [edgeId, setEdgeId] = useState(''), [step, setStep] = useState<number | null>(null), [expanded, setExpanded] = useState(false), [error, setError] = useState('')
  const flow = useRef<DiagramFlow | null>(null)
  const node = artifact.meaning.components.find(n => n.id === selected)
  const edge = artifact.meaning.connections.find(e => e.id === edgeId)
  const evidenceIds = edge?.evidence_ids ?? node?.evidence_ids ?? []
  const printSvg = useMemo(() => `data:image/svg+xml;charset=utf-8,${encodeURIComponent(diagramSvg(doc))}`, [doc])
  useEffect(() => { if (step !== null && doc.steps[step]) void flow.current?.fitView({ nodes: doc.steps[step]!.node_ids.map(id => ({ id })), maxZoom: 1.15, padding: .4, duration: matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 180 }) }, [step, doc])
  async function download(format: 'svg' | 'png' | 'json') {
    try {
      if (format !== 'json') { await exportDiagram(doc, format); return }
      const url = URL.createObjectURL(new Blob([JSON.stringify({ exported_at: new Date().toISOString(), artifact }, null, 2)], { type: 'application/json' }))
      const a = document.createElement('a'); a.href = url; a.download = `kien-truc-${artifact.commit.slice(0, 10)}.json`; a.click(); window.setTimeout(() => URL.revokeObjectURL(url), 2000)
    } catch (cause) { setError(explain(cause)) }
  }
  function select(path: string, identity = '') {
    if (identity.startsWith('node:')) { setSelected(identity.slice(5)); setEdgeId('') }
    else { setEdgeId(identity); const edge = doc.edges.find(e => e.id === identity); setSelected(edge?.source ?? doc.nodes.find(n => n.path === path)?.id ?? '') }
  }
  return <section className={`repo-semantic${expanded ? ' is-expanded' : ''}`}><div className="repo-diagram-actions"><span>{artifact.origin !== 'static' ? 'AI tổng hợp có bằng chứng' : 'Thông tin đọc trên máy'}</span><div><button type="button" onClick={() => void flow.current?.fitView({ padding: .2 })}>Vừa khung</button><button type="button" aria-pressed={expanded} onClick={() => setExpanded(v => !v)}>{expanded ? 'Thu gọn sơ đồ' : 'Mở rộng sơ đồ'}</button><details><summary>Xuất sơ đồ</summary><div className="repo-export-buttons">{(['svg', 'png'] as const).map(type => <button type="button" key={type} onClick={() => void download(type)}>{type.toUpperCase()}</button>)}</div></details></div></div>
    {error && <FormNotice error>{error}</FormNotice>}
    {doc.nodes.length ? <div className="repo-semantic-grid"><div><div className="repo-semantic-canvas"><DiagramCanvas value={doc} selected="" selectedNode={selected} expanded={[]} activeStep={step} onChoose={select} onExpand={noop} onInit={value => { flow.current = value }} onMove={noop} camera={null} /></div>
      <p className="repo-legend">Mũi tên mô tả cách các phần phối hợp. Nhấn thành phần hoặc đường nối để đọc bằng chứng.</p>
      {doc.steps.length > 0 && <div className="repo-walkthrough"><strong>Khám phá cách dự án hoạt động</strong>{step === null ? <button type="button" onClick={() => setStep(0)}>Xem từng bước</button> : <><p>{step + 1}/{doc.steps.length} · {doc.steps[step]?.title}</p><button type="button" disabled={step === 0} onClick={() => setStep(Math.max(0, step - 1))}>Trước</button><button type="button" disabled={step === doc.steps.length - 1} onClick={() => setStep(Math.min(doc.steps.length - 1, step + 1))}>Tiếp</button><button type="button" onClick={() => { const next = doc.edges.find(e => e.id === doc.steps[step]?.edge_ids[0]); if (next) select('', next.id) }}>Xem bằng chứng bước này</button><button type="button" onClick={() => setStep(null)}>Thoát hướng dẫn</button></>}</div>}
    </div><aside className="repo-role-details"><h3>{edge ? edge.label : node ? node.label : 'Chọn một thành phần'}</h3>{node && <p>{node.role}</p>}{(node || edge) && <p className="repo-basis">{(edge?.basis ?? node?.basis) === 'documented' ? 'Được mô tả trong tài liệu; chưa xác minh hành vi khi chạy.' : 'Có bằng chứng trong mã hoặc cấu hình.'}</p>}{artifact.evidence.filter(p => evidenceIds.includes(p.id)).map(p => <ReadEvidence key={p.id} project={project} evidence={p} architecture />)}
      <details open={!node}><summary>Danh sách thành phần</summary><ul>{artifact.meaning.components.map(part => <li key={part.id}><button type="button" onClick={() => { setSelected(part.id); setEdgeId('') }}>{part.label}</button></li>)}</ul></details></aside></div> : <p>Chưa đủ bằng chứng để dựng sơ đồ. Thông tin được giữ là phần tổng quan ở trên.</p>}
    <div className="sr-diagram-print"><h2>Kiến trúc dự án</h2><p>{artifact.repository_url} · {artifact.commit}</p><img src={printSvg} alt="Sơ đồ kiến trúc dự án" /><p>{artifact.meaning.limitations?.join(' ')}</p></div>
  </section>
}

function ArchitecturePanel({ project, archived }: { project: string; archived: boolean }) {
  const sync = useRepositorySync(), [parameters] = useSearchParams()
  const historical = parameters.get("artifact_commit")
  const latestHead = sync?.overview?.commits[0]?.sha, prepared = sync?.status?.prepared_commit
  const architectureUrl = `/projects/${project}/architecture${historical ? `?commit=${historical}` : ""}`
  const [view, setView] = useState<Architecture | null>(null), [error, setError] = useState(''), [job, setJob] = useState<Job | null>(null), [busy, setBusy] = useState(false), [preview, setPreview] = useState<Preview | null>(null), [metadata, setMetadata] = useState(false), [excerpt, setExcerpt] = useState(false), [generation, setGeneration] = useState<AiJob | null>(null)
  const flight = useRef(false), alive = useRef(true)
  useEffect(() => {
    let active = true
    alive.current = true
    productRequest<Architecture>(architectureUrl).then(async data => {
      if (!active) return
      setView(data)
      if (!historical && data.active_job && !['completed', 'partial'].includes(data.active_job.status)) setJob(data.active_job)
      else if (!historical && !data.artifact && data.current_commit && !archived) {
        const created = await productRequest<Job>(`/projects/${project}/analysis-jobs`, 'POST', { operation: 'index', commit: data.current_commit, idempotency_key: `architecture-initial-${data.current_commit}` })
        if (active) setJob(created)
      }
    }).catch(cause => { if (alive.current) setError(explain(cause)) })
    return () => { active = false; alive.current = false }
  }, [project, archived, architectureUrl, historical, latestHead, prepared])
  useEffect(() => {
    if (!generation || !['queued', 'running'].includes(generation.status)) return
    let active = true, polling = false
    const timer = window.setInterval(async () => {
      if (polling) return
      polling = true
      try {
        const value = await productRequest<AiJob>(`/projects/${project}/architecture/generations/${generation.id}`)
        if (!active) return
        if (value.status === 'completed') { const next = await productRequest<Architecture>(architectureUrl); if (active) { setView(next); setPreview(null) } }
        if (active) setGeneration(value)
      } catch (cause) { if (active) setError(explain(cause)) } finally { polling = false }
    }, 3000)
    return () => { active = false; window.clearInterval(timer) }
  }, [project, generation, architectureUrl])
  async function refresh(job?: Job) {
    if (job && ['failed', 'interrupted'].includes(job.status)) return
    try { const next = await productRequest<Architecture>(architectureUrl); if (alive.current) setView(next) }
    catch (cause) { if (alive.current) setError(explain(cause)) }
  }
  async function act(action: 'update' | 'preview' | 'generate') {
    if (flight.current || archived) return
    flight.current = true; setBusy(true); setError('')
    try {
      if (action === 'update' && view?.current_commit) {
        const next = await productRequest<Job>(`/projects/${project}/analysis-jobs`, 'POST', { operation: 'index', commit: view.current_commit, idempotency_key: crypto.randomUUID() }); setJob(next)
        if (terminal(next)) await refresh(next)
      } else if (action === 'preview' && view?.artifact) {
        setPreview(await productRequest<Preview>(`/projects/${project}/architecture/context-preview`, 'POST', { commit: view.artifact.commit })); setMetadata(false); setExcerpt(false)
      } else if (action === 'generate' && preview) {
        const value = await productRequest<AiJob>(`/projects/${project}/architecture/generations`, 'POST', { commit: preview.commit, context_hash: preview.context_hash, allow_metadata_egress: metadata, allow_excerpt_egress: excerpt, idempotency_key: crypto.randomUUID() }); setGeneration(value)
      }
    } catch (cause) { setError(explain(cause)) } finally { flight.current = false; setBusy(false) }
  }
  const artifact = view?.artifact
  return <div className="repo-architecture"><div className="repo-section-intro"><div><p className="repo-eyebrow">HIỂU DỰ ÁN</p><h2>Kiến trúc dự án</h2><p>Dự án làm gì, các phần chính có vai trò gì và chúng phối hợp ra sao?</p></div>{artifact && <div className="repo-provenance"><span>Dựa trên nhánh {view.default_branch || 'đã phân tích'}</span><span>Cập nhật {new Date(artifact.created_at).toLocaleString('vi-VN')}</span><details><summary>Xem phiên bản đã phân tích</summary><code>{artifact.commit}</code><span>{artifact.model ?? 'Thông tin xác định trên máy'}</span><Link to={`?section=explorer&mode=architecture&artifact_commit=${artifact.commit}`}>Mở bản đã lưu tại phiên bản này</Link></details></div>}</div>
    {error && <FormNotice error>{error} <button type="button" onClick={() => void refresh()}>Kết nối lại</button></FormNotice>}
    {!view && !error && <p role="status">Đang mở thông tin kiến trúc…</p>}
    {view?.notice && <FormNotice>{view.notice}{historical && <Link to="?section=explorer&mode=architecture"> Về tổng quan hiện tại</Link>}</FormNotice>}
    {view?.update_available && <FormNotice>Dự án có phiên bản mới. Sơ đồ đang xem vẫn được giữ. <button type="button" disabled={busy || archived} onClick={() => void act('update')}>Đọc phiên bản mới</button></FormNotice>}
    {job && <JobProgress key={job.id} project={project} value={job} onFinish={finished => void refresh(finished)} />}
    {artifact && <><div className="repo-introduction"><span className="repo-type">{({ web: 'Ứng dụng web', library: 'Thư viện', cli: 'Công cụ dòng lệnh', toolkit: 'Bộ công cụ và quy trình', documentation: 'Kho tài liệu', mixed: 'Dự án hỗn hợp', unknown: 'Chưa xác định loại dự án' })[artifact.meaning.project_type]}</span><p>{artifact.meaning.introduction}</p></div><SemanticDiagram key={`${artifact.commit}:${artifact.context_hash}:${artifact.origin}`} project={project} artifact={artifact} />
      <details className="repo-limitations"><summary>Những điều sơ đồ chưa thể kết luận</summary><ul>{artifact.meaning.limitations?.map((item, i) => <li key={i}>{item}</li>)}</ul></details>
      <section className="repo-ai-section"><div><h3>{artifact.origin !== 'static' ? 'Giải thích bằng AI đã lưu' : 'Tạo kiến trúc dễ hiểu bằng AI'}</h3><p>trợ lý đọc những trích đoạn bạn đồng ý gửi để tổng hợp vai trò và luồng phối hợp. Mở lại kết quả không gọi AI.</p></div><button type="button" disabled={busy || archived || ['queued', 'running'].includes(generation?.status ?? '')} onClick={() => void act('preview')}>Xem dữ liệu trước khi gửi</button>
        {preview && <div className="repo-context-preview"><h4>Dữ liệu sẽ gửi trợ lý</h4><p>{preview.excerpts.length} file · {preview.bytes} byte · phiên bản {preview.commit.slice(0, 10)}</p>{preview.excerpts.map(piece => <details key={piece.evidence.id}><summary>{piece.evidence.path} · dòng {piece.evidence.line_start}–{piece.evidence.line_end}</summary><pre tabIndex={0}>{piece.content}</pre></details>)}<label><input type="checkbox" checked={metadata} onChange={e => setMetadata(e.target.checked)} /> Tôi đồng ý gửi thông tin dự án và bằng chứng đã hiển thị.</label><label><input type="checkbox" checked={excerpt} onChange={e => setExcerpt(e.target.checked)} /> Tôi đồng ý gửi các trích đoạn nội dung ở trên cho trợ lý.</label><button type="button" className="primary-button" disabled={!metadata || !excerpt || busy || !preview.excerpts.length || ['queued', 'running'].includes(generation?.status ?? '')} onClick={() => void act('generate')}>Tạo sơ đồ kiến trúc bằng AI</button></div>}
        {generation && <p role="status">{generation.status === 'completed' ? 'Đã lưu kiến trúc do AI tổng hợp.' : generation.status === 'failed' ? 'AI chưa tạo được kết quả. Phần thông tin hiện có vẫn được giữ; hệ thống không tự gửi lại.' : "trợ lý đang đọc bằng chứng và tạo sơ đồ…"}</p>}{generation?.result?.error_code && <details><summary>Chi tiết lỗi AI</summary><code>{generation.result.error_code}</code></details>}
      </section></>}
  </div>
}

type ImpactAiList = components['schemas']['ImpactAiExplanationList']
type ImpactHub = components['schemas']['ImpactHub']
type ImpactEdgeFact = components['schemas']['ImpactEdgeFact']
const strengthShortLabel: Record<ImpactDetail['impact_strength'], string> = {
  high: 'Ưu tiên cao',
  medium: 'Trung bình',
  low: 'Ưu tiên thấp',
}
const basenameOf = (path: string) => {
  const idx = path.lastIndexOf('/')
  return idx >= 0 ? path.slice(idx + 1) : path
}
function githubBlobUrl(
  repositoryUrl: string | null | undefined,
  commitSha: string,
  filePath: string,
): string | null {
  if (!repositoryUrl || !commitSha || !filePath) return null
  const cleanRepo = repositoryUrl.trim().replace(/\/+$/, '').replace(/\.git$/i, '')
  if (!/^https:\/\/github\.com\/[^/]+\/[^/]+$/i.test(cleanRepo)) return null
  const encodedPath = filePath
    .replace(/^\/+/, '')
    .split('/')
    .map(seg => encodeURIComponent(seg))
    .join('/')
  return `${cleanRepo}/blob/${encodeURIComponent(commitSha)}/${encodedPath}`
}
const symbolMatchesAny = (imp: string, changed: string[]) =>
  changed.some(cs => imp === cs || cs.startsWith(`${imp}.`) || imp.startsWith(`${cs}.`))

function CompactEvidenceTable({ project, commit, facts }: { project: string; commit: string; facts: ImpactEdgeFact[] }) {
  const [query, setQuery] = useState('')
  const [visibleCount, setVisibleCount] = useState(10)
  const [expanded, setExpanded] = useState<Record<string, { busy: boolean; source?: Source; error?: string }>>({})

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    if (!q) return facts
    return facts.filter(
      f =>
        f.source_path.toLowerCase().includes(q) ||
        f.target_path.toLowerCase().includes(q) ||
        (f.snippet ?? '').toLowerCase().includes(q) ||
        (f.imported_symbols ?? []).some(s => s.toLowerCase().includes(q)),
    )
  }, [facts, query])

  async function toggleContext(fact: ImpactEdgeFact) {
    const key = `${fact.source_path}::${fact.target_path}::${fact.line ?? 0}`
    if (expanded[key]?.source) {
      setExpanded(prev => {
        const next = { ...prev }
        delete next[key]
        return next
      })
      return
    }
    setExpanded(prev => ({ ...prev, [key]: { busy: true } }))
    try {
      const anchor = fact.line ?? 1
      const start = Math.max(1, anchor - 5)
      const end = start + 12
      const loaded = await productRequest<Source>(
        `/projects/${project}/snapshots/${commit}/source?path=${encodeURIComponent(fact.target_path)}&start=${start}&end=${end}`,
      )
      setExpanded(prev => ({ ...prev, [key]: { busy: false, source: loaded } }))
    } catch (cause) {
      setExpanded(prev => ({ ...prev, [key]: { busy: false, error: explain(cause) } }))
    }
  }

  return (
    <div className="repo-evidence-table-wrap">
      <div className="repo-evidence-toolbar">
        <input
          type="search"
          className="repo-evidence-search"
          aria-label="Lọc bảng bằng chứng cạnh import"
          placeholder="Tìm theo tên file, lệnh import hoặc hàm/lớp…"
          value={query}
          onChange={e => { setQuery(e.target.value); setVisibleCount(10) }}
        />
        <span className="repo-count-chip">Hiện {Math.min(visibleCount, filtered.length)}/{filtered.length} cạnh</span>
      </div>
      {filtered.length === 0 ? (
        <p className="repo-impact-empty">Không có cạnh import nào khớp từ khóa hiện tại.</p>
      ) : (
        <ul className="repo-evidence-compact-list">
          {filtered.slice(0, visibleCount).map(fact => {
            const key = `${fact.source_path}::${fact.target_path}::${fact.line ?? 0}`
            const state = expanded[key]
            return (
              <li key={key} className="repo-evidence-row">
                <div className="repo-evidence-row-head">
                  <div className="repo-evidence-row-route">
                    <strong>{basenameOf(fact.target_path)}</strong>
                    <span className="repo-evidence-dir" aria-hidden="true">import từ</span>
                    <strong>{basenameOf(fact.source_path)}</strong>
                    {fact.line != null && <span className="repo-count-chip">dòng {fact.line}</span>}
                  </div>
                  <button
                    type="button"
                    className="repo-sort-btn"
                    disabled={state?.busy}
                    onClick={() => void toggleContext(fact)}
                  >
                    {state?.busy ? 'Đang mở…' : state?.source ? 'Ẩn ±5 dòng' : 'Xem ±5 dòng'}
                  </button>
                </div>
                <code className="repo-evidence-subpath">{fact.target_path}</code>
                {fact.snippet && <code className="repo-evidence-snippet">{fact.snippet}</code>}
                {state?.error && <FormNotice error>{state.error}</FormNotice>}
                {state?.source && <pre className="repo-evidence-context-pre" tabIndex={0}>{state.source.content}</pre>}
              </li>
            )
          })}
        </ul>
      )}
      {filtered.length > visibleCount && (
        <button type="button" className="repo-sort-btn" onClick={() => setVisibleCount(v => v + 15)}>
          Xem thêm {Math.min(15, filtered.length - visibleCount)} cạnh nữa
        </button>
      )}
    </div>
  )
}

function ChangePanel({
  project,
  commit,
  commits,
  pullRequests = [],
  activePr = null,
  archived,
  role,
  onSelectCommit,
}: {
  project: string
  commit: string
  commits: Overview['commits']
  pullRequests?: PullRequest[]
  activePr?: PullRequest | null
  archived: boolean
  role: 'owner' | 'member'
  onSelectCommit: (sha: string) => void
}) {
  const [params, setParams] = useSearchParams()
  const effectiveBase = activePr?.base_sha ?? ''
  const [job, setJob] = useState<Job | null>(null), [result, setResult] = useState<Impact | null>(null), [error, setError] = useState(''), [busy, setBusy] = useState(false), [selected, setSelected] = useState('')
  const [loadedFromCache, setLoadedFromCache] = useState(false)
  const [scopeMode, setScopeMode] = useState<'all' | 'mine'>(params.get('scope_mode') === 'mine' ? 'mine' : 'all')
  const [teamStore, setTeamStore] = useState<{ scope: string; value: TeamImpactStatus | null }>({ scope: '', value: null })
  const [ackBusy, setAckBusy] = useState(false)
  const [ackError, setAckError] = useState('')
  const [ackNotice, setAckNotice] = useState('')
  const [showNoteBox, setShowNoteBox] = useState(false)
  const [ackNote, setAckNote] = useState('')
  const [inspectedImpact, setInspectedImpact] = useState<string | null>(null)
  const [hiddenHubs, setHiddenHubs] = useState<string[]>([])
  const [sortMode, setSortMode] = useState<'impact' | 'name'>('impact')
  const [copiedTests, setCopiedTests] = useState('')
  const [aiStore, setAiStore] = useState<{ scope: string; items: ImpactAiExplanation[] }>({ scope: '', items: [] })
  const [serviceOverviewStore, setServiceOverviewStore] = useState<{ scope: string; value: CommitServiceImpactOverview | null }>({ scope: '', value: null })
  const [impactView, setImpactView] = useState<'service' | 'file'>(() =>
    params.get('impactView') === 'file' ? 'file' : 'service',
  )
  const [fileQuery, setFileQuery] = useState(''), [fileFilter, setFileFilter] = useState<'all' | 'impacted' | 'unlinked' | 'test'>('all')
  const [fileSource, setFileSource] = useState<{ key: string; value: Source } | null>(null), [sourceBusy, setSourceBusy] = useState(false), [sourceError, setSourceError] = useState('')
  const flight = useRef(false)
  const acceptedJob = useRef('')
  const live = useRef(true), inputRevision = useRef(0)
  useEffect(() => { live.current = true; return () => { live.current = false } }, [])
  const aiScope = result ? `${project}:${result.target}:${result.base ?? ''}` : ''
  useEffect(() => {
    if (!result || !aiScope) return
    let active = true
    const qs = `commit=${result.target}${result.base ? `&base=${result.base}` : ''}`
    productRequest<ImpactAiList>(`/projects/${project}/impact-explanations?${qs}`)
      .then(data => { if (active) setAiStore({ scope: aiScope, items: data.items ?? [] }) })
      .catch(() => { /* Shared AI list is optional on older fixtures or offline snapshots. */ })
    return () => { active = false }
  }, [project, result, aiScope])
  useEffect(() => {
    if (!result || !aiScope) return
    let active = true
    const qs = result.base ? `?base=${result.base}` : ''
    productRequest<TeamImpactStatus>(`/projects/${project}/commits/${result.target}/impact-status${qs}`)
      .then(data => {
        if (!active) return
        setTeamStore({ scope: aiScope, value: data })
        if (data.my_ack?.note) setAckNote(data.my_ack.note)
        const wps = data.my_watch_paths ?? []
        if (scopeMode === 'mine' && wps.length > 0) {
          const hit = (p: string) => wps.some(wp => p === wp || p.startsWith(`${wp}/`))
          const scoped = result.changes.filter(
            c => hit(c.path) || (c.direct_dependents ?? []).some(hit) || (c.indirect_dependents ?? []).some(hit),
          )
          if (scoped.length > 0) {
            setSelected(prev => (prev && scoped.some(c => c.path === prev) ? prev : scoped[0]!.path))
          }
        }
      })
      .catch(() => { /* Optional on older fixtures without collaboration service. */ })
    return () => { active = false }
  }, [project, result, aiScope, scopeMode])
  useEffect(() => {
    if (!result || !aiScope) return
    let active = true
    const qs = `commit=${result.target}${result.base ? `&base=${result.base}` : ''}`
    productRequest<CommitServiceImpactOverview>(`/projects/${project}/changes/service-overview?${qs}`)
      .then(data => {
        if (active) setServiceOverviewStore({ scope: aiScope, value: data })
      })
      .catch(() => {
        if (active) setServiceOverviewStore({ scope: aiScope, value: null })
      })
    return () => { active = false }
  }, [project, result, aiScope])
  const serviceOverviewLoading = Boolean(result && aiScope && serviceOverviewStore.scope !== aiScope)
  const serviceOverview = useMemo(
    () => (serviceOverviewStore.scope === aiScope ? serviceOverviewStore.value : null),
    [serviceOverviewStore, aiScope],
  )
  function switchImpactView(nextView: 'service' | 'file') {
    setImpactView(nextView)
    setParams(previous => {
      const next = new URLSearchParams(previous)
      next.set('impactView', nextView)
      return next
    }, { replace: true })
  }
  function handleServiceDeepAiSaved(saved: ServiceDeepAiExplanation) {
    setServiceOverviewStore(prev =>
      prev.scope === aiScope && prev.value
        ? {
            scope: aiScope,
            value: {
              ...prev.value,
              service_ai_explanations: {
                ...(prev.value.service_ai_explanations ?? {}),
                [saved.service_id]: saved,
              },
            },
          }
        : prev,
    )
  }
  function handleInspectServiceFiles(filterPrefix: string, firstFile?: string) {
    setFileQuery(filterPrefix)
    setFileFilter('all')
    if (firstFile) {
      setSelected(firstFile)
      setInspectedImpact(null)
    }
    switchImpactView('file')
  }
  const teamStatus = useMemo(() => (teamStore.scope === aiScope ? teamStore.value : null), [teamStore, aiScope])
  const savedAiItems = useMemo(() => (aiStore.scope === aiScope ? aiStore.items : []), [aiStore, aiScope])
  function recordAiSaved(saved: ImpactAiExplanation) {
    setAiStore(prev => {
      const current = prev.scope === aiScope ? prev.items : []
      const next = current.filter(item => !(item.source_path === saved.source_path && item.impacted_path === saved.impacted_path))
      return { scope: aiScope, items: [saved, ...next] }
    })
  }
  async function copyPytestCommand(paths: string[], labelKey: string) {
    const pyPaths = Array.from(new Set(paths.filter(p => p.endsWith('.py'))))
    if (!pyPaths.length) return
    try {
      await navigator.clipboard.writeText(`pytest ${pyPaths.join(' ')}`)
      setCopiedTests(labelKey)
      window.setTimeout(() => setCopiedTests(prev => (prev === labelKey ? '' : prev)), 2200)
    } catch { /* Clipboard may be unavailable in restricted contexts. */ }
  }
  async function copyJsTestCommand(paths: string[], labelKey: string) {
    const jsPaths = Array.from(new Set(paths.filter(p => /\.(?:js|jsx|ts|tsx)$/i.test(p))))
    if (!jsPaths.length) return
    const runner = jsPaths.some(p => /\.spec\.[jt]sx?$/i.test(p)) ? 'npx jest' : 'npx vitest run'
    try {
      await navigator.clipboard.writeText(`${runner} ${jsPaths.join(' ')}`)
      setCopiedTests(labelKey)
      window.setTimeout(() => setCopiedTests(prev => (prev === labelKey ? '' : prev)), 2200)
    } catch { /* Clipboard may be unavailable in restricted contexts. */ }
  }
  function applyImpactResult(checked: Impact) {
    setResult(checked)
    setInspectedImpact(null)
    const highCountBySource = new Map<string, number>()
    for (const item of checked.impacted_files ?? []) {
      if (item.relation === 'direct' && item.impact_strength === 'high') {
        highCountBySource.set(item.source_path, (highCountBySource.get(item.source_path) ?? 0) + 1)
      }
    }
    const ranked = [...checked.changes].sort((a, b) => {
      const ha = highCountBySource.get(a.path) ?? 0
      const hb = highCountBySource.get(b.path) ?? 0
      if (hb !== ha) return hb - ha
      const ta = (a.direct_impact_count ?? 0) * 3 + (a.indirect_impact_count ?? 0)
      const tb = (b.direct_impact_count ?? 0) * 3 + (b.indirect_impact_count ?? 0)
      if (tb !== ta) return tb - ta
      return a.path.localeCompare(b.path)
    })
    if (ranked[0]) setSelected(ranked[0].path)
  }
  async function submit() {
    if (flight.current) return
    flight.current = true; setBusy(true); setError(''); setLoadedFromCache(false)
    const started = inputRevision.current
    try {
      const value = await productRequest<Job>(`/projects/${project}/analysis-jobs`, 'POST', { operation: 'changes', commit, ...(effectiveBase ? { base: effectiveBase } : {}), idempotency_key: crypto.randomUUID() })
      if (!live.current || started !== inputRevision.current) return
      acceptedJob.current = value.id; setJob(value); setInspectedImpact(null); setParams(previous => { const next = new URLSearchParams(previous); next.set('job', value.id); next.delete('base'); return next }, { replace: true })
    } catch (cause) { if (live.current) setError(explain(cause)) } finally { flight.current = false; if (live.current) setBusy(false) }
  }
  useEffect(() => {
    const identity = params.get('job')
    let active = true
    if (identity) {
      productRequest<Job>(`/projects/${project}/analysis-jobs/${identity}`).then(value => { if (active && value.commit === commit && value.operation === 'changes') { acceptedJob.current = value.id; setJob(value) } }).catch(cause => { if (active) setError(explain(cause)) })
      return () => { active = false }
    }
    if (!commit) return () => { active = false }
    const qs = new URLSearchParams({ commit })
    if (effectiveBase) qs.set('base', effectiveBase)
    productRequest<CachedImpact>(`/projects/${project}/changes/cached?${qs.toString()}`)
      .then(cached => {
        if (!active) return
        if (cached.available && cached.job && cached.impact && cached.impact.target === commit && cached.impact.schema_version === '1.0.0') {
          acceptedJob.current = cached.job.id
          setJob(null)
          setLoadedFromCache(true)
          applyImpactResult(cached.impact)
        } else if (params.get('scope_mode') === 'mine' && !archived) {
          void submit()
        }
      })
      .catch(() => { /* Cache lookup is optional on older fixtures without /changes/cached. */ })
    return () => { active = false }
    // A keyed commit/base lifetime prevents old results appearing under new inputs.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [project, commit, effectiveBase])
  async function complete(value: Job) {
    if (acceptedJob.current === value.id) setJob(value)
    if (!value.result || !['completed', 'partial'].includes(value.status)) return
    try {
      const checked = await productRequest<Impact>(`/projects/${project}/analysis-jobs/${value.id}/impact`)
      if (acceptedJob.current !== value.id) return
      if (checked.target !== commit || checked.schema_version !== '1.0.0' || !Array.isArray(checked.changes) || !checked.impact) throw new Error('Kết quả không khớp phiên bản đã chọn.')
      setLoadedFromCache(false)
      applyImpactResult(checked)
    } catch (cause) { if (acceptedJob.current === value.id) setError(explain(cause)) }
  }
  async function submitImpactAck(status: 'verified_safe' | 'needs_discussion') {
    if (!result || ackBusy) return
    setAckBusy(true); setAckError(''); setAckNotice('')
    try {
      const saved = await productRequest<ImpactAckView>(
        `/projects/${project}/commits/${result.target}/impact-ack`,
        'PUT',
        { status, note: status === 'needs_discussion' ? ackNote.trim() : '' },
      )
      setShowNoteBox(false)
      setAckNotice(
        status === 'verified_safe'
          ? 'Đã ghi nhận xác nhận an toàn cho vùng bạn phụ trách — tác giả và nhóm sẽ thấy trạng thái này.'
          : 'Đã ghi nhận yêu cầu trao đổi lại — tác giả commit sẽ thấy ghi chú của bạn ngay trong danh sách thành viên bị ảnh hưởng.',
      )
      const qs = result.base ? `?base=${result.base}` : ''
      const refreshed = await productRequest<TeamImpactStatus>(
        `/projects/${project}/commits/${result.target}/impact-status${qs}`,
      ).catch(() => null)
      if (refreshed) setTeamStore({ scope: aiScope, value: refreshed })
      else setTeamStore(prev => (prev.scope === aiScope && prev.value ? { scope: aiScope, value: { ...prev.value, my_ack: saved } } : prev))
      notifyRefresh()
    } catch (cause) {
      setAckError(explain(cause))
    } finally {
      setAckBusy(false)
    }
  }
  function changeScopeMode(nextMode: 'all' | 'mine') {
    setScopeMode(nextMode)
    if (nextMode === 'mine' && result && myWatchPaths.length > 0) {
      const scoped = result.changes.filter(changeTouchesMyScope)
      if (scoped.length > 0 && (!selected || !scoped.some(c => c.path === selected))) {
        setSelected(scoped[0]!.path)
        setInspectedImpact(null)
      }
    }
    setParams(previous => {
      const next = new URLSearchParams(previous)
      if (nextMode === 'mine') next.set('scope_mode', 'mine')
      else next.delete('scope_mode')
      return next
    }, { replace: true })
  }
  const selectedChange = result?.changes.find(item => item.path === selected)
  const fileCommit = selectedChange?.change === 'deleted' && result?.base ? result.base : result?.target ?? commit
  const sourceKey = `${fileCommit}:${selected}`
  async function loadSelectedFile() {
    if (!selected || !result || sourceBusy) return
    if (fileSource?.key === sourceKey) { setFileSource(null); return }
    setSourceBusy(true); setSourceError('')
    try {
      const value = await productRequest<Source>(`/projects/${project}/snapshots/${fileCommit}/source?path=${encodeURIComponent(selected)}&start=1&end=100`)
      if (value.commit === fileCommit && value.path === selected) setFileSource({ key: sourceKey, value })
    } catch (cause) { setSourceError(explain(cause)) }
    finally { setSourceBusy(false) }
  }
  const itemImpactCount = (item: Impact['changes'][number]) => {
    if ((item.direct_impact_count ?? 0) + (item.indirect_impact_count ?? 0) > 0) return { direct: item.direct_impact_count ?? 0, indirect: item.indirect_impact_count ?? 0 }
    if (!result) return { direct: 0, indirect: 0 }
    return {
      direct: result.impact.direct.filter(path => result.impact.paths[path]?.[0] === item.path).length,
      indirect: result.impact.indirect.filter(path => result.impact.paths[path]?.[0] === item.path).length,
    }
  }
  const highDirectBySource = useMemo(() => {
    const map = new Map<string, number>()
    for (const item of result?.impacted_files ?? []) {
      if (item.relation === 'direct' && item.impact_strength === 'high') {
        map.set(item.source_path, (map.get(item.source_path) ?? 0) + 1)
      }
    }
    return map
  }, [result])
  const myWatchPaths = teamStatus?.my_watch_paths ?? []
  const inMyScope = (path: string) =>
    myWatchPaths.some(wp => path === wp || path.startsWith(`${wp}/`))
  const myScopeActive = scopeMode === 'mine' && myWatchPaths.length > 0
  const isTestPath = (path: string) => /(?:^|\/)(?:tests?|__tests__)\/|(?:^|\/)test_[^/]+|\.(?:spec|test)\.[^/]+$/i.test(path)
  const changeTouchesMyScope = (item: Impact['changes'][number]) =>
    inMyScope(item.path) ||
    (item.direct_dependents ?? []).some(inMyScope) ||
    (item.indirect_dependents ?? []).some(inMyScope)
  const filteredChanges = (result?.changes ?? []).filter(item => {
    if (myScopeActive && !changeTouchesMyScope(item)) return false
    if (fileQuery.trim() && !item.path.toLowerCase().includes(fileQuery.trim().toLowerCase())) return false
    const counts = itemImpactCount(item)
    if (fileFilter === 'impacted') return counts.direct + counts.indirect > 0
    if (fileFilter === 'unlinked') return counts.direct + counts.indirect === 0
    if (fileFilter === 'test') return isTestPath(item.path)
    return true
  }).sort((a, b) => {
    if (sortMode === 'name') return a.path.localeCompare(b.path)
    const ha = highDirectBySource.get(a.path) ?? 0
    const hb = highDirectBySource.get(b.path) ?? 0
    if (hb !== ha) return hb - ha
    const ca = itemImpactCount(a), cb = itemImpactCount(b)
    const sa = ca.direct * 3 + ca.indirect, sb = cb.direct * 3 + cb.indirect
    if (sb !== sa) return sb - sa
    return a.path.localeCompare(b.path)
  })
  const impactedFileCount = (result?.changes ?? []).filter(item => { const c = itemImpactCount(item); return c.direct + c.indirect > 0 }).length
  const fallbackImpact = (kind: 'direct' | 'indirect') =>
    (result?.impact[kind] ?? []).filter(path => !selected || result?.impact.paths[path]?.[0] === selected || path === selected)
  const directItems = selectedChange?.direct_dependents?.length ? selectedChange.direct_dependents : fallbackImpact('direct')
  const indirectItems = selectedChange?.indirect_dependents?.length ? selectedChange.indirect_dependents : fallbackImpact('indirect')
  const detailByPath = useMemo(() => {
    const map = new Map<string, ImpactDetail>()
    for (const item of result?.impacted_files ?? []) map.set(item.path, item)
    return map
  }, [result])
  const detailByPair = useMemo(() => {
    const map = new Map<string, ImpactDetail>()
    for (const item of result?.impacted_files ?? []) map.set(`${item.source_path}::${item.path}`, item)
    return map
  }, [result])
  const edgeFactMap = useMemo(() => {
    const map = new Map<string, ImpactEdgeFact>()
    for (const f of result?.edge_facts ?? []) map.set(`${f.source_path}::${f.target_path}`, f)
    return map
  }, [result])
  const hubCountMap = useMemo(() => {
    const map = new Map<string, number>()
    for (const h of result?.hub_paths ?? []) map.set(h.path, h.dependent_count)
    return map
  }, [result])
  const resolveDetail = (path: string, kind: 'direct' | 'indirect'): ImpactDetail => {
    const exact = selected ? detailByPair.get(`${selected}::${path}`) : undefined
    const found = exact ?? detailByPath.get(path)
    const testFlag = found?.is_test ?? isTestPath(path)
    const roleLabel = found?.role_label ?? (testFlag ? 'Kiểm thử tự động' : 'Module mã nguồn')
    const roleCategory = found?.role_category ?? (testFlag ? 'test' : 'module')
    const purposeSummary = found?.purpose_summary ?? `Tệp mã nguồn ${basenameOf(path)} trong phạm vi phân tích.`
    const topSymbols = found?.top_symbols ?? []

    if (kind === 'direct') {
      if (found && found.relation === 'direct' && (!selected || found.source_path === selected)) {
        return found
      }
      const srcPath = selected || found?.source_path || result?.changes[0]?.path || path
      const srcObj = result?.changes.find(c => c.path === srcPath)
      const srcSyms = srcObj?.changed_symbols?.map(s => s.name) ?? []
      const edge = edgeFactMap.get(`${srcPath}::${path}`)
      const impSyms = edge?.imported_symbols ?? []
      const matched = impSyms.filter(s => symbolMatchesAny(s, srcSyms))
      const strength: ImpactDetail['impact_strength'] =
        srcObj?.change === 'deleted' || matched.length > 0
          ? 'high'
          : srcSyms.length > 0 && impSyms.length > 0
            ? 'low'
            : 'medium'
      const reasonText =
        strength === 'high' && matched.length > 0
          ? `Dùng trực tiếp ${matched.slice(0, 3).join(', ')} từ ${basenameOf(srcPath)} — trùng phần vừa sửa.`
          : strength === 'low'
            ? `Chỉ dùng ${impSyms.slice(0, 3).join(', ')} từ ${basenameOf(srcPath)} (không nằm trong phần vừa sửa).`
            : `Import trực tiếp từ ${basenameOf(srcPath)} (chưa thu hẹp theo từng hàm/lớp).`
      const suggestedCheck =
        testFlag && path.endsWith('.py')
          ? strength === 'low'
            ? `Ưu tiên thấp: có thể bỏ qua trước, chỉ chạy lại nếu nghi ngờ ảnh hưởng chung ở ${basenameOf(srcPath)}.`
            : `Nên chạy lại file test này: pytest ${path}`
          : strength === 'high'
            ? `Kiểm tra các lời gọi tới ${matched.slice(0, 2).join(', ') || basenameOf(srcPath)} trong ${basenameOf(path)}.`
            : `Rà soát nhanh phần dùng ${basenameOf(srcPath)} nếu thay đổi ở mức toàn file.`
      const evidenceContext = edge?.snippet && edge.line != null
        ? [{ line: edge.line, text: edge.snippet, highlighted: true }]
        : found && found.source_path === srcPath
          ? found.evidence_context ?? []
          : []
      return {
        path,
        source_path: srcPath,
        relation: 'direct',
        distance: 1,
        is_test: testFlag,
        impact_strength: strength,
        role_label: roleLabel,
        role_category: roleCategory,
        purpose_summary: purposeSummary,
        top_symbols: topSymbols,
        imported_symbols: impSyms,
        matched_changed_symbols: matched,
        source_changed_symbols: srcSyms,
        reason_text: reasonText,
        suggested_check: suggestedCheck,
        evidence_line: edge?.line ?? null,
        evidence_context: evidenceContext,
        usage_lines: found && found.source_path === srcPath ? found.usage_lines ?? [] : [],
        hop_steps: [],
        via_hub: null,
      }
    }

    // Indirect: ALWAYS honor the exact chain starting from the currently selected changed file!
    if (
      found &&
      found.relation === 'indirect' &&
      (!selected || found.source_path === selected) &&
      (found.hop_steps?.length ?? 0) > 0
    ) {
      return found
    }
    const perFileChain = selected ? selectedChange?.indirect_chains?.[path] : undefined
    const globalChain = result?.impact.paths[path]
    const chain =
      perFileChain && perFileChain.length >= 3
        ? perFileChain
        : globalChain && globalChain.length >= 3 && (!selected || globalChain[0] === selected)
          ? globalChain
          : selected
            ? [selected, path]
            : globalChain ?? [path]
    const srcPath = selected || chain[0] || result?.changes[0]?.path || path
    const srcObj = result?.changes.find(c => c.path === srcPath)
    const srcSyms = srcObj?.changed_symbols?.map(s => s.name) ?? []

    const hopSteps =
      chain.length >= 3
        ? chain.slice(0, -1).map((fromPath, idx) => {
            const toPath = chain[idx + 1]!
            const fact = edgeFactMap.get(`${fromPath}::${toPath}`)
            const syms = fact?.imported_symbols ?? []
            const isHubHop = hubCountMap.has(toPath) && idx < chain.length - 2
            const symNote = syms.length ? `dùng ${syms.slice(0, 3).join(', ')}${syms.length > 3 ? ` (+${syms.length - 3})` : ''}` : `import nguyên file ${basenameOf(fromPath)}`
            let step1Status = ''
            if (idx === 0 && srcSyms.length > 0 && syms.length > 0) {
              step1Status = syms.some(s => symbolMatchesAny(s, srcSyms))
                ? ' — chạm phần vừa sửa'
                : ' — KHÔNG nằm trong phần vừa sửa'
            }
            const hubNote = isHubHop ? ` (cầu nối trung tâm — ${hubCountMap.get(toPath)} nhánh đi qua)` : ''
            return {
              step: idx + 1,
              from_path: fromPath,
              to_path: toPath,
              line: fact?.line ?? null,
              imported_symbols: syms,
              explanation: `${basenameOf(toPath)} ${symNote} từ ${basenameOf(fromPath)}${step1Status}${hubNote}.`,
              is_hub: isHubHop,
            }
          })
        : []

    const intermediateHubs = chain.slice(1, -1).filter(p => hubCountMap.has(p))
    const viaHub = intermediateHubs.length
      ? intermediateHubs.reduce((best, cur) => ((hubCountMap.get(cur) ?? 0) > (hubCountMap.get(best) ?? 0) ? cur : best))
      : null
    const step1 = hopSteps[0]
    const step1Syms = step1?.imported_symbols ?? []
    const step1Matches = step1Syms.some(s => symbolMatchesAny(s, srcSyms))
    const step1Broken = Boolean(step1 && srcSyms.length > 0 && step1Syms.length > 0 && !step1Matches)
    const hubOutHop = viaHub ? hopSteps.find(h => h.from_path === viaHub) : undefined
    const hubUnrelated = Boolean(
      viaHub &&
        hubOutHop &&
        hubOutHop.imported_symbols.length > 0 &&
        (!srcSyms.length || !hubOutHop.imported_symbols.some(s => symbolMatchesAny(s, srcSyms))),
    )
    const indStrength: ImpactDetail['impact_strength'] =
      step1Broken || hubUnrelated || (viaHub && !step1Matches) ? 'low' : 'medium'
    const firstTarget = chain.length >= 2 ? basenameOf(chain[1]!) : basenameOf(path)
    const reasonText = step1Broken
      ? `Ít khả năng bị ảnh hưởng (đứt mạch ngay Bước 1): ${firstTarget} chỉ dùng ${step1Syms.slice(0, 3).join(', ')} (không bị sửa) từ ${basenameOf(srcPath)}.`
      : hubUnrelated && viaHub && hubOutHop
        ? `Đi qua cầu nối trung tâm ${basenameOf(viaHub)}: ${basenameOf(hubOutHop.to_path)} chỉ lấy ${hubOutHop.imported_symbols.slice(0, 3).join(', ')} từ ${basenameOf(viaHub)}, không trực tiếp lấy phần vừa sửa của ${basenameOf(srcPath)}.`
        : `Ảnh hưởng gián tiếp qua ${Math.max(2, chain.length - 1)} bước từ ${basenameOf(srcPath)}${viaHub ? ` (qua cầu nối trung tâm ${basenameOf(viaHub)})` : ''}.`
    const suggestedCheck = step1Broken
      ? `Ưu tiên rất thấp — có thể bỏ qua trước trừ khi thay đổi ở ${basenameOf(srcPath)} tác động toàn module.`
      : testFlag && path.endsWith('.py')
        ? `Cân nhắc chạy lại: pytest ${path}`
        : `Kiểm tra Bước 1 (${basenameOf(srcPath)} → ${firstTarget}) trước để xác nhận thay đổi có truyền tiếp hay không.`
    const lastFact = chain.length >= 2 ? edgeFactMap.get(`${chain[chain.length - 2]!}::${path}`) : undefined
    return {
      path,
      source_path: srcPath,
      relation: 'indirect',
      distance: Math.max(2, chain.length - 1),
      is_test: testFlag,
      impact_strength: indStrength,
      role_label: roleLabel,
      role_category: roleCategory,
      purpose_summary: purposeSummary,
      top_symbols: topSymbols,
      imported_symbols: lastFact?.imported_symbols ?? found?.imported_symbols ?? [],
      matched_changed_symbols: [],
      source_changed_symbols: srcSyms,
      reason_text: reasonText,
      suggested_check: suggestedCheck,
      evidence_line: lastFact?.line ?? found?.evidence_line ?? null,
      evidence_context:
        lastFact?.snippet && lastFact.line != null
          ? [{ line: lastFact.line, text: lastFact.snippet, highlighted: true }]
          : found?.evidence_context ?? [],
      usage_lines: found?.usage_lines ?? [],
      hop_steps: hopSteps,
      via_hub: viaHub,
    }
  }
  const aiFor = (sourcePath: string, impactedPath: string): ImpactAiExplanation | null =>
    savedAiItems.find(item => item.source_path === sourcePath && item.impacted_path === impactedPath)
    ?? savedAiItems.find(item => item.impacted_path === impactedPath)
    ?? null

  // Commit-wide action summary for fresher devs ("Where do I start?")
  const allImpactedDetails = result?.impacted_files ?? []
  const commitPriorityCodeCount = allImpactedDetails.filter(
    d => d.relation === 'direct' && !d.is_test && d.impact_strength !== 'low',
  ).length
  const commitPriorityTestPaths = allImpactedDetails
    .filter(d => d.relation === 'direct' && d.is_test && d.impact_strength !== 'low')
    .map(d => d.path)
  const commitLowNoiseCount = allImpactedDetails.filter(d => d.impact_strength === 'low').length

  const directResolvedAll = directItems.map(path => resolveDetail(path, 'direct'))
  const directResolved = myScopeActive
    ? directResolvedAll.filter(d => inMyScope(d.path))
    : directResolvedAll
  const directPriority = directResolved
    .filter(d => !d.is_test && d.impact_strength !== 'low')
    .sort((a, b) => (a.impact_strength === 'high' ? 0 : 1) - (b.impact_strength === 'high' ? 0 : 1))
  const directPriorityTests = directResolved
    .filter(d => d.is_test && d.impact_strength !== 'low')
    .sort((a, b) => (a.impact_strength === 'high' ? 0 : 1) - (b.impact_strength === 'high' ? 0 : 1))
  const directLowCode = directResolved.filter(d => !d.is_test && d.impact_strength === 'low')
  const directLowTests = directResolved.filter(d => d.is_test && d.impact_strength === 'low')
  const directLowAll = [...directLowCode, ...directLowTests]
  const directLowGroups = (() => {
    const buckets = new Map<string, ImpactDetail[]>()
    for (const item of directLowAll) {
      const syms = item.imported_symbols?.slice(0, 3) ?? []
      const label = syms.length ? syms.join(', ') : 'Import mức file'
      const list = buckets.get(label) ?? []
      list.push(item)
      buckets.set(label, list)
    }
    return [...buckets.entries()].sort((a, b) => b[1].length - a[1].length || a[0].localeCompare(b[0]))
  })()
  const directPyTests = directPriorityTests.filter(d => d.path.endsWith('.py')).map(d => d.path)
  const directJsTests = directPriorityTests.filter(d => /\.(?:js|jsx|ts|tsx)$/i.test(d.path)).map(d => d.path)

  const indirectResolvedAll = indirectItems.map(path => resolveDetail(path, 'indirect'))
  const indirectResolved = myScopeActive
    ? indirectResolvedAll.filter(d => inMyScope(d.path))
    : indirectResolvedAll
  const myScopePriorityDetails = allImpactedDetails.filter(
    d => inMyScope(d.path) && d.impact_strength !== 'low',
  )
  const myScopeTestPaths = myScopePriorityDetails.filter(d => d.is_test).map(d => d.path)
  const myScopeDirectCodeCount = myScopePriorityDetails.filter(d => !d.is_test).length
  const myScopeChangedCount = (result?.changes ?? []).filter(c => inMyScope(c.path)).length
  const myScopeTotalTouched = myScopeChangedCount + myScopePriorityDetails.length
  const affectedMembers = teamStatus?.affected_members ?? []
  const unaffectedCount = teamStatus?.unaffected_member_count ?? 0
  const activeHubs: ImpactHub[] = (result?.hub_paths ?? []).filter(hub =>
    indirectResolved.some(item => item.via_hub === hub.path),
  )
  const visibleIndirect = hiddenHubs.length
    ? indirectResolved.filter(item => !item.via_hub || !hiddenHubs.includes(item.via_hub))
    : indirectResolved
  const hiddenIndirectCount = indirectResolved.length - visibleIndirect.length
  const indirectAttention = visibleIndirect.filter(d => d.impact_strength !== 'low')
  const indirectLow = visibleIndirect.filter(d => d.impact_strength === 'low')
  const toggleHubFilter = (hubPath: string) =>
    setHiddenHubs(prev => (prev.includes(hubPath) ? prev.filter(p => p !== hubPath) : [...prev, hubPath]))

  const inspectedDetail = inspectedImpact
    ? resolveDetail(
        inspectedImpact,
        directItems.includes(inspectedImpact) ? 'direct' : 'indirect',
      )
    : null

  const selectedUnsupported = !!selected && (
    (result?.impact.coverage.unsupported_files ?? []).includes(selected) || !/\.(?:py|js|jsx|ts|tsx)$/i.test(selected)
  )
  const fileClues = (result?.unresolved_clues ?? []).filter(clue => !selected || clue.changed_path === selected)
  const matchedRoot = result?.source_roots?.find(r => selected === r || selected.startsWith(`${r}/`))
  const relevantEdgeFacts = (() => {
    const all = result?.edge_facts ?? []
    if (!selected) return all
    const chainEdgeKeys = new Set<string>()
    for (const seq of Object.values(selectedChange?.indirect_chains ?? {})) {
      for (let i = 0; i < seq.length - 1; i += 1) chainEdgeKeys.add(`${seq[i]}::${seq[i + 1]}`)
    }
    return all.filter(
      f =>
        f.source_path === selected ||
        f.target_path === selected ||
        chainEdgeKeys.has(`${f.source_path}::${f.target_path}`),
    )
  })()
  const relatedProof = result?.evidence.filter(p => !selected || p.path === selected || directItems.includes(p.path) || result.impact.paths[selected]?.includes(p.path)) ?? []
  const symbolActionLabel: Record<string, string> = { added: 'Thêm mới', modified: 'Sửa', deleted: 'Xóa' }

  const renderDirectCard = (detail: ImpactDetail) => {
    const savedAi = aiFor(detail.source_path, detail.path)
    return (
      <li key={detail.path} className={`repo-impact-card strength-${detail.impact_strength}`}>
        <button type="button" className="repo-impact-card-btn" onClick={() => setInspectedImpact(detail.path)}>
          <div className="repo-impact-card-top">
            <div className="repo-impact-file-heading">
              <strong className="repo-impact-file-name">{basenameOf(detail.path)}</strong>
              <code className="repo-impact-card-path">{detail.path}</code>
            </div>
            <div className="repo-impact-card-pills">
              <span className={`impact-role-pill cat-${detail.role_category}`}>{detail.role_label}</span>
              <span className={`impact-strength-pill is-${detail.impact_strength}`}>{strengthShortLabel[detail.impact_strength]}</span>
              {!selected && <span className="repo-count-chip">← từ {basenameOf(detail.source_path)}</span>}
              {savedAi && <span className="impact-ai-saved-pill">✨ AI đã lưu</span>}
            </div>
          </div>
          <p className="repo-impact-card-purpose">{detail.purpose_summary}</p>
          <p className="repo-impact-card-reason">{detail.reason_text}</p>
        </button>
      </li>
    )
  }

  const renderIndirectCard = (detail: ImpactDetail) => {
    const savedAi = aiFor(detail.source_path, detail.path)
    const chain =
      (selected ? selectedChange?.indirect_chains?.[detail.path] : undefined) ??
      detail.hop_steps?.flatMap((s, i) => (i === 0 ? [s.from_path, s.to_path] : [s.to_path])) ??
      result?.impact.paths[detail.path] ??
      [detail.source_path, detail.path]
    const isStep1Broken = detail.reason_text.includes('đứt mạch ngay Bước 1')
    return (
      <li key={detail.path} className={`repo-impact-card strength-${detail.impact_strength}`}>
        <button type="button" className="repo-impact-card-btn" onClick={() => setInspectedImpact(detail.path)}>
          <div className="repo-impact-card-top">
            <div className="repo-impact-file-heading">
              <strong className="repo-impact-file-name">{basenameOf(detail.path)}</strong>
              <code className="repo-impact-card-path">{detail.path}</code>
            </div>
            <div className="repo-impact-card-pills">
              <span className={`impact-role-pill cat-${detail.role_category}`}>{detail.role_label}</span>
              <span className="repo-count-chip">{detail.distance} bước</span>
              {isStep1Broken && <span className="impact-broken-pill">Đứt mạch Bước 1</span>}
              {detail.via_hub && <span className="impact-hub-pill">Qua {basenameOf(detail.via_hub)}</span>}
              {savedAi && <span className="impact-ai-saved-pill">✨ AI đã lưu</span>}
            </div>
          </div>
          <p className="repo-impact-card-purpose">{detail.purpose_summary}</p>
          <p className="repo-impact-card-reason">{detail.reason_text}</p>
          <p className="repo-impact-path">{chain.join(' → ')}</p>
        </button>
      </li>
    )
  }

  return <div className="repo-changes">
    <ChangeCompareBar
      commit={commit}
      commits={commits}
      pullRequests={pullRequests}
      activePr={activePr}
      resolvedBase={result?.base ?? null}
      busy={busy}
      running={Boolean(job && !terminal(job))}
      archived={archived}
      onSelectTarget={onSelectCommit}
      onAnalyze={() => void submit()}
    />
    {error && <FormNotice error>{error}</FormNotice>}{job && <JobProgress key={job.id} project={project} value={job} onUpdate={next => { if (acceptedJob.current === next.id) setJob(next) }} onFinish={value => void complete(value)} />}
    {result && <><div className="repo-pair-bar"><p className="repo-pair">{result.base ? result.base.slice(0, 10) : 'Trước commit đầu tiên'} → {result.target.slice(0, 10)}{result.merge_commit && result.first_parent ? ' · So với phiên bản cha chính của commit gộp nhánh' : ''}{result.source_roots?.length ? ` · Gốc mã nguồn: ${result.source_roots.join(', ')}` : ''}</p>{loadedFromCache && <span className="repo-cache-pill">⚡ Đã tải từ dữ liệu đã lưu</span>}</div><div className="repo-impact-stats"><div><strong>{result.changes.length}</strong><span>file thay đổi</span></div><div><strong>{result.impact.direct.length}</strong><span>có thể ảnh hưởng trực tiếp</span></div><div><strong>{result.impact.indirect.length}</strong><span>có thể ảnh hưởng qua nhiều bước</span></div></div>
      {(myWatchPaths.length > 0 || affectedMembers.length > 0) && (
        <section className="repo-team-impact-card" aria-label="Phạm vi phụ trách và xác nhận 2 chiều">
          {myWatchPaths.length > 0 && (
            <div className="repo-scope-bar">
              <div className="repo-scope-info">
                <span className="repo-scope-badge">🎯 Vùng bạn phụ trách</span>
                <span className="repo-scope-paths">
                  {myWatchPaths.slice(0, 3).map(wp => <code key={wp}>{wp}</code>)}
                  {myWatchPaths.length > 3 && <small>+{myWatchPaths.length - 3}</small>}
                </span>
                <span className="repo-scope-summary">
                  {myScopeTotalTouched > 0
                    ? `Chạm ${myScopeDirectCodeCount} file mã nguồn & ${myScopeTestPaths.length} test ưu tiên${myScopeChangedCount > 0 ? ` (${myScopeChangedCount} file sửa trực tiếp)` : ''}.`
                    : 'Commit này chưa chạm file ưu tiên nào trong vùng bạn phụ trách.'}
                </span>
              </div>
              <div className="repo-scope-toggle" role="group" aria-label="Chế độ lọc theo vùng phụ trách">
                <button type="button" aria-pressed={myScopeActive} onClick={() => changeScopeMode('mine')}>
                  Chỉ vùng của tôi ({myScopeTotalTouched})
                </button>
                <button type="button" aria-pressed={!myScopeActive} onClick={() => changeScopeMode('all')}>
                  Toàn bộ commit
                </button>
              </div>
            </div>
          )}

          {myWatchPaths.length > 0 && (
            <div className="repo-ack-bar">
              <div className="repo-ack-actions">
                {myScopeTestPaths.some(p => p.endsWith('.py')) && (
                  <button type="button" className="impact-copy-cmd-btn" onClick={() => void copyPytestCommand(myScopeTestPaths, 'myscope')}>
                    {copiedTests === 'myscope' ? '✓ Đã sao chép pytest vùng của tôi' : `📋 Copy lệnh test vùng của tôi (${myScopeTestPaths.filter(p => p.endsWith('.py')).length})`}
                  </button>
                )}
                <button
                  type="button"
                  className={`repo-ack-btn is-safe${teamStatus?.my_ack?.status === 'verified_safe' ? ' is-selected' : ''}`}
                  disabled={ackBusy || archived}
                  onClick={() => void submitImpactAck('verified_safe')}
                >
                  {teamStatus?.my_ack?.status === 'verified_safe' ? '✓ Bạn đã xác nhận an toàn' : '✓ Đã kiểm tra — Vùng của tôi an toàn'}
                </button>
                <button
                  type="button"
                  className={`repo-ack-btn is-issue${teamStatus?.my_ack?.status === 'needs_discussion' ? ' is-selected' : ''}`}
                  disabled={ackBusy || archived}
                  onClick={() => setShowNoteBox(v => !v)}
                >
                  {teamStatus?.my_ack?.status === 'needs_discussion' ? '⚠ Đã báo cần trao đổi' : '⚠ Cần trao đổi lại'}
                </button>
              </div>
              {showNoteBox && (
                <div className="repo-ack-note-form">
                  <input
                    type="text"
                    aria-label="Ghi chú lý do cần trao đổi"
                    value={ackNote}
                    maxLength={500}
                    onChange={e => setAckNote(e.target.value)}
                    placeholder="Ghi ngắn gọn vấn đề cần trao đổi (vd: thiếu tham số github_id ở routes/auth.py)…"
                    disabled={ackBusy}
                  />
                  <button type="button" className="primary-button" disabled={ackBusy} onClick={() => void submitImpactAck('needs_discussion')}>
                    {ackBusy ? 'Đang gửi…' : 'Gửi phản hồi cho nhóm'}
                  </button>
                </div>
              )}
              {ackError && <FormNotice error>{ackError}</FormNotice>}
              {ackNotice && <FormNotice>{ackNotice}</FormNotice>}
            </div>
          )}

          {affectedMembers.length > 0 && (
            <div className="repo-affected-members">
              <div className="repo-affected-head">
                <strong>Thành viên bị ảnh hưởng &amp; trạng thái xác nhận 2 chiều ({affectedMembers.length})</strong>
                {unaffectedCount > 0 && (
                  <span className="repo-count-chip">Không gửi làm phiền {unaffectedCount} thành viên không liên quan</span>
                )}
              </div>
              <ul className="repo-affected-grid">
                {affectedMembers.map(member => (
                  <li key={member.user_id} className="repo-affected-card">
                    <div className="repo-affected-top">
                      <strong>
                        {member.github_login ? `@${member.github_login}` : member.display_name}
                        {member.is_author && <small> (tác giả)</small>}
                      </strong>
                      <span className="repo-count-chip">
                        {(member.high_count ?? 0) > 0
                          ? `${member.high_count} Cao`
                          : (member.medium_count ?? 0) > 0
                            ? `${member.medium_count} Trung bình`
                            : (member.cross_service_count ?? 0) > 0
                              ? `${member.cross_service_count} Service chéo`
                              : '0 Trung bình'}
                        {((member.high_count ?? 0) > 0 || (member.medium_count ?? 0) > 0) && (member.cross_service_count ?? 0) > 0
                          ? ` · ${member.cross_service_count} Service chéo`
                          : ''}
                        {(member.test_count ?? 0) > 0 ? ` · ${member.test_count} Test` : ''}
                      </span>
                    </div>
                    {(member.matched_watch_paths?.length ?? 0) > 0 && (
                      <div className="repo-affected-scopes">
                        Vùng chạm: <code>{member.matched_watch_paths!.slice(0, 2).join(', ')}</code>
                      </div>
                    )}
                    {(member.cross_service_reasons?.length ?? 0) > 0 && (
                      <div className="repo-affected-scopes">
                        {member.cross_service_reasons![0]}
                      </div>
                    )}
                    <div className="repo-affected-ack">
                      {member.ack_status === 'verified_safe' ? (
                        <span className="impact-test-pill">✓ Đã kiểm tra an toàn</span>
                      ) : member.ack_status === 'needs_discussion' ? (
                        <span className="impact-strength-pill is-high">
                          ⚠ Cần trao đổi{member.ack_note ? `: “${member.ack_note}”` : ''}
                        </span>
                      ) : (
                        <span className="impact-strength-pill is-medium">● Chờ kiểm tra</span>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>
      )}
      <div className="repo-impact-view-switch" role="region" aria-label="Chế độ xem phân tích ảnh hưởng">
        <div className="repo-impact-view-tabs" role="group" aria-label="Chuyển đổi giữa tổng quát theo Service và chi tiết theo File">
          <button
            type="button"
            aria-pressed={impactView === 'service'}
            onClick={() => switchImpactView('service')}
          >
            🌐 Tổng quát theo Service
            {serviceOverview && ` (${serviceOverview.changed_services?.length ?? 0} đổi · ${serviceOverview.cross_service_impacts?.filter(i => i.role === 'caller').length ?? 0} ảnh hưởng chéo)`}
          </button>
          <button
            type="button"
            aria-pressed={impactView === 'file'}
            onClick={() => switchImpactView('file')}
          >
            📄 Chi tiết theo File ({result.changes.length})
          </button>
        </div>
        <span className="repo-impact-view-hint">
          {impactView === 'service'
            ? 'Góc nhìn nhanh cấp hệ thống cho cả nhóm · bấm «Xem chi tiết file» trên từng Service để soi từng dòng.'
            : 'Góc nhìn sâu cấp file, hàm (AST) và cây phụ thuộc chi tiết cho lập trình viên review code.'}
        </span>
      </div>

      {impactView === 'service' ? (
        <ServiceImpactOverview
          project={project}
          overview={serviceOverview}
          loading={serviceOverviewLoading}
          archived={archived}
          onServiceAiSaved={handleServiceDeepAiSaved}
          onInspectServiceFiles={handleInspectServiceFiles}
        />
      ) : (
      <>
      <section className="repo-action-summary" aria-label="Tóm tắt việc cần kiểm tra trước">
        <div className="repo-action-summary-main">
          <strong>Bắt đầu từ đâu với commit này?</strong>
          {allImpactedDetails.length > 0 ? (
            <p>
              Tập trung trước vào <strong>{commitPriorityCodeCount} file mã nguồn</strong> chạm hàm/lớp vừa sửa
              {commitPriorityTestPaths.length > 0 && <> và <strong>{commitPriorityTestPaths.length} file test</strong> nên chạy lại</>}
              {commitLowNoiseCount > 0 && <> ({commitLowNoiseCount} file chỉ dùng phần không đổi hoặc đứt mạch đã được thu gọn để tránh rối mắt)</>}.
            </p>
          ) : (
            <p>Chọn từng file đã thay đổi ở cột bên trái để xem nội dung sửa và các file phụ thuộc.</p>
          )}
        </div>
        <div className="repo-action-summary-tools">
          {commitPriorityTestPaths.some(p => p.endsWith('.py')) && (
            <button type="button" className="impact-copy-cmd-btn" onClick={() => void copyPytestCommand(commitPriorityTestPaths, 'commit')}>
              {copiedTests === 'commit' ? '✓ Đã sao chép lệnh pytest' : `📋 Copy lệnh chạy test ưu tiên (${commitPriorityTestPaths.filter(p => p.endsWith('.py')).length})`}
            </button>
          )}
          <details className="repo-fresher-guide">
            <summary>? Đọc nhanh 30 giây cho người mới</summary>
            <ul>
              <li><strong>Ảnh hưởng trực tiếp vs Nhiều bước:</strong> Trực tiếp là file import thẳng file vừa sửa; Nhiều bước là file phụ thuộc gián tiếp qua 1–2 file trung gian.</li>
              <li><strong>Chạm hàm/lớp vừa sửa vs Chỉ import cùng file:</strong> Hệ thống so khớp đúng hàm/lớp đã sửa. File chỉ import một class/hàm không hề đổi sẽ tự động xếp xuống <em>Ưu tiên thấp</em>.</li>
              <li><strong>Cầu nối trung tâm (Hub):</strong> File được rất nhiều nơi dùng chung (như <code>schema.py</code>, <code>composition.py</code>) dễ kéo theo hàng chục file gián tiếp — hãy kiểm tra Bước 1 trước.</li>
              <li><strong>Phân tích tĩnh không phải kết luận lỗi:</strong> Đây là gợi ý giúp bạn biết nên kiểm tra và chạy test nào trước, không thay thế việc chạy kiểm thử thực tế.</li>
            </ul>
          </details>
        </div>
      </section>
      {result.impact.coverage.status === 'partial' && <FormNotice>Chưa đủ dữ liệu để kết luận toàn bộ ảnh hưởng. Xem phạm vi đã phân tích ở dưới.</FormNotice>}
      <div className="repo-change-grid">
        <section className="repo-change-sidebar">
          <div className="repo-change-sidebar-head">
            <h3>File đã thay đổi</h3>
            <div className="repo-sidebar-head-right">
              <button
                type="button"
                className="repo-sort-btn"
                title="Đổi thứ tự sắp xếp danh sách file đã thay đổi"
                onClick={() => setSortMode(prev => (prev === 'impact' ? 'name' : 'impact'))}
              >
                {sortMode === 'impact' ? '↓ Theo ảnh hưởng' : '↓ A → Z'}
              </button>
              <span className="repo-count-chip">{filteredChanges.length}/{result.changes.length}</span>
            </div>
          </div>
          <input type="search" className="repo-change-search" aria-label="Tìm trong danh sách file thay đổi" placeholder="Tìm theo tên file hoặc thư mục…" value={fileQuery} onChange={e => setFileQuery(e.target.value)} />
          <div className="repo-change-filters" role="group" aria-label="Lọc file đã thay đổi">
            {([['all', 'Tất cả'], ['impacted', `Có ảnh hưởng (${impactedFileCount})`], ['unlinked', '0 liên kết'], ['test', 'Test']] as const).map(([key, label]) => (
              <button key={key} type="button" aria-pressed={fileFilter === key} onClick={() => setFileFilter(key)}>{label}</button>
            ))}
          </div>
          <ul className="repo-change-list">{filteredChanges.length === 0 ? <li className="repo-empty-row">Không có file nào khớp bộ lọc hiện tại.</li> : filteredChanges.map(item => {
            const counts = itemImpactCount(item)
            const semTier = item.semantic_impact ?? 'functional'
            const hasImpact = semTier !== 'cosmetic' && counts.direct + counts.indirect > 0
            const highCnt = highDirectBySource.get(item.path) ?? 0
            return <li key={item.path}><button type="button" aria-pressed={selected === item.path} onClick={() => { setSelected(item.path); setInspectedImpact(null); setSourceError('') }}>
              <span className="repo-change-row-top">
                <span className={`repo-change-badge ${item.change}`}>{({ added: 'Thêm', modified: 'Sửa', deleted: 'Xóa' })[item.change]}</span>
                <span className="repo-change-row-path">
                  <strong className="repo-change-file-name">{basenameOf(item.path)}</strong>
                  <code>{item.path}</code>
                </span>
              </span>
              <span className="repo-change-row-meta">
                {semTier === 'cosmetic' ? (
                  <span className="repo-semantic-pill is-cosmetic">Hình thức · Không ảnh hưởng</span>
                ) : semTier === 'observational' ? (
                  <span className="repo-semantic-pill is-observational">
                    Chỉ log/debug{counts.direct > 0 ? ` · ${counts.direct} trực tiếp (thấp)` : ' · Tác động thấp'}
                  </span>
                ) : (
                  <span className={hasImpact ? 'is-impacted' : ''}>
                    {hasImpact
                      ? `${highCnt > 0 ? `${highCnt} ưu tiên cao · ` : ''}${counts.direct} trực tiếp${counts.indirect ? ` · ${counts.indirect} gián tiếp` : ''}`
                      : 'Chưa thấy file dùng'}
                  </span>
                )}
                {item.added_lines != null && item.removed_lines != null && <span className="repo-line-delta">+{item.added_lines} −{item.removed_lines}</span>}
              </span>
            </button></li>
          })}</ul>
        </section>
        <section className="repo-change-detail">
          {inspectedDetail ? (
            <ImpactInspector
              key={`${inspectedDetail.source_path}::${inspectedDetail.path}`}
              project={project}
              repositoryUrl={result.repository_url}
              commit={result.target}
              base={result.base ?? null}
              detail={inspectedDetail}
              role={role}
              archived={archived}
              aiExplanation={aiFor(inspectedDetail.source_path, inspectedDetail.path)}
              onAiSaved={recordAiSaved}
              onBack={() => setInspectedImpact(null)}
              onSelectSource={path => { setSelected(path); setInspectedImpact(null) }}
            />
          ) : <>
            <div className="repo-change-detail-head">
              <div className="repo-detail-title-row">
                <div style={{ minWidth: 0 }}>
                  <h3>{selected ? basenameOf(selected) : 'Chọn file để đọc nội dung thay đổi & ảnh hưởng'}</h3>
                  {selected && (() => {
                    const ghUrl = githubBlobUrl(result.repository_url, fileCommit, selected)
                    return ghUrl ? (
                      <a
                        className="repo-github-path-link"
                        href={ghUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                        title={`Mở ${selected} trên GitHub`}
                      >
                        <code className="repo-detail-full-path">{selected}</code>
                        <span aria-hidden="true">↗</span>
                      </a>
                    ) : (
                      <code className="repo-detail-full-path">{selected}</code>
                    )
                  })()}
                </div>
                {selected && (
                  <button type="button" className="repo-sort-btn" onClick={() => setSelected('')}>
                    Xem tổng cả commit
                  </button>
                )}
              </div>
              {selected && <div className="repo-change-detail-bar">
                <div className="repo-change-detail-badges">
                  {selectedChange && <span className={`repo-change-badge ${selectedChange.change}`}>{({ added: 'Thêm mới', modified: 'Đã sửa', deleted: 'Đã xóa' })[selectedChange.change]}</span>}
                  {selectedChange?.semantic_impact === 'cosmetic' && (
                    <span className="repo-semantic-pill is-cosmetic">Hình thức (No-op) · Không lan truyền</span>
                  )}
                  {selectedChange?.semantic_impact === 'observational' && (
                    <span className="repo-semantic-pill is-observational">Chỉ log/debug · Tác động thấp</span>
                  )}
                  {selectedChange?.added_lines != null && selectedChange?.removed_lines != null && <span className="repo-count-chip">+{selectedChange.added_lines} / −{selectedChange.removed_lines} dòng</span>}
                  {matchedRoot && <span className="repo-root-chip">Gốc mã {matchedRoot}/</span>}
                </div>
                <div className="repo-change-detail-actions">
                  {(() => {
                    const ghUrl = githubBlobUrl(result.repository_url, fileCommit, selected)
                    return ghUrl ? (
                      <a
                        className="repo-github-btn"
                        href={ghUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                        title={`Mở mã nguồn ${selected} trực tiếp trên GitHub`}
                      >
                        Mở trên GitHub ↗
                      </a>
                    ) : null
                  })()}
                  <button type="button" disabled={sourceBusy} onClick={() => void loadSelectedFile()}>{sourceBusy ? 'Đang đọc…' : fileSource?.key === sourceKey ? 'Ẩn nội dung file' : 'Xem toàn bộ file'}</button>
                </div>
              </div>}
            </div>
            {sourceError && <FormNotice error>{sourceError}</FormNotice>}
            {fileSource?.key === sourceKey && <pre className="repo-file-source-preview" tabIndex={0} aria-label={`Nội dung ${selected}`}><code>{fileSource.value.content}</code></pre>}
            {selectedChange && <section className="repo-diff-card" aria-label="Nội dung vừa thay đổi trong file">
              <div className="repo-diff-head">
                <h4>1. Nội dung vừa thay đổi trong file</h4>
                <span>
                  {selectedChange.semantic_impact === 'cosmetic'
                    ? 'Chỉ thay đổi hình thức (không đổi logic)'
                    : selectedChange.semantic_impact === 'observational'
                      ? 'Chỉ thêm/sửa log/debug (tác động thấp)'
                      : selectedChange.changed_symbols?.length
                        ? `${selectedChange.changed_symbols.length} hàm/lớp thay đổi`
                        : ({ added: 'File mới thêm vào dự án', modified: 'Nội dung file đã thay đổi', deleted: 'File đã bị xóa ở phiên bản mới' })[selectedChange.change]}
                </span>
              </div>
              {selectedChange.semantic_impact === 'cosmetic' && (
                <div className="repo-semantic-callout is-cosmetic" role="status">
                  <strong>Không lan truyền ảnh hưởng:</strong>{' '}
                  {selectedChange.semantic_reason || 'Chỉ thay đổi dòng trống, khoảng trắng, comment hoặc định dạng'} — phân tích AST/Token xác nhận không làm thay đổi logic thực thi, nên hệ thống đã tự động chặn báo động sang các file và service khác.
                </div>
              )}
              {selectedChange.semantic_impact === 'observational' && (
                <div className="repo-semantic-callout is-observational" role="status">
                  <strong>Thay đổi quan sát / log mức thấp:</strong>{' '}
                  {selectedChange.semantic_reason || 'Chỉ thêm/sửa câu lệnh log/debug'} — các file gọi trực tiếp vẫn được liệt kê ở mức <em>Ưu tiên thấp</em> để rà soát nhanh nguy cơ lỗi runtime hoặc rò rỉ dữ liệu nhạy cảm.
                </div>
              )}
              {(selectedChange.changed_symbols?.length ?? 0) > 0 && <ul className="repo-symbol-chips">{selectedChange.changed_symbols!.map(sym => <li key={`${sym.kind}:${sym.name}`} className={`sym-${sym.change}`}><code>{sym.kind === 'class' ? 'C' : 'ƒ'} {sym.name}</code><span>{symbolActionLabel[sym.change]}{sym.line_start ? ` · dòng ${sym.line_start}${sym.line_end && sym.line_end !== sym.line_start ? `–${sym.line_end}` : ''}` : ''}</span></li>)}</ul>}
              {(selectedChange.diff_excerpt?.length ?? 0) > 0 ? <details open className="repo-diff-details"><summary>Xem diff thay đổi ({selectedChange.diff_excerpt!.length} dòng{selectedChange.diff_truncated ? ' · đã cắt gọn' : ''})</summary><pre className="repo-diff-lines" tabIndex={0}>{selectedChange.diff_excerpt!.map((line, index) => <span key={index} className={line.startsWith('+') ? 'diff-add' : line.startsWith('-') ? 'diff-del' : line.startsWith('@@') ? 'diff-hunk' : 'diff-ctx'}>{line}</span>)}</pre></details>
                : <p className="repo-diff-empty">{selectedChange.diff_truncated ? 'Ẩn preview diff vì nội dung chứa chuỗi giống bí mật/token hoặc vượt giới hạn hiển thị.' : 'Chưa có preview diff văn bản cho file này (file nhị phân, ngoài phạm vi đọc hoặc dữ liệu cũ trước nâng cấp).'}</p>}
            </section>}
            {selectedChange?.semantic_impact !== 'cosmetic' && (
            <>
            {(directResolved.length > 0 || indirectResolved.length > 0) && (
              <p className="repo-impact-disclaimer">Bấm vào từng thẻ bên dưới để xem chức năng file, đoạn code ngữ cảnh ±3 dòng và gợi ý kiểm tra cụ thể (đây là gợi ý từ phân tích tĩnh, chưa phải kết luận lỗi thực tế).</p>
            )}
            <div className="repo-impact-columns">
              <div className="repo-impact-box">
                <h4>Ảnh hưởng trực tiếp ({directResolved.length}{myScopeActive && directResolved.length !== directItems.length ? `/${directItems.length}` : ''})</h4>
                {directResolved.length > 0 ? (
                  <div className="repo-impact-groups">
                    {directPriority.length > 0 && (
                      <div className="repo-impact-group">
                        <h5 className="repo-impact-group-title is-priority">Chạm hàm/lớp vừa sửa — ưu tiên kiểm tra ({directPriority.length})</h5>
                        <ul>{directPriority.map(renderDirectCard)}</ul>
                      </div>
                    )}
                    {directPriorityTests.length > 0 && (
                      <div className="repo-impact-group">
                        <div className="repo-impact-group-head">
                          <h5 className="repo-impact-group-title is-test">Test nên chạy lại trước ({directPriorityTests.length})</h5>
                          {directPyTests.length > 0 && (
                            <button type="button" className="impact-copy-cmd-btn is-compact" onClick={() => void copyPytestCommand(directPyTests, 'direct')}>
                              {copiedTests === 'direct' ? '✓ Đã sao chép' : '📋 Copy pytest'}
                            </button>
                          )}
                          {directJsTests.length > 0 && (
                            <button type="button" className="impact-copy-cmd-btn is-compact" onClick={() => void copyJsTestCommand(directJsTests, 'direct-js')}>
                              {copiedTests === 'direct-js' ? '✓ Đã sao chép' : '📋 Copy JS/TS test'}
                            </button>
                          )}
                        </div>
                        <ul>{directPriorityTests.map(renderDirectCard)}</ul>
                      </div>
                    )}
                    {directLowAll.length > 0 && (
                      <details className="repo-impact-low-group" open={directPriority.length === 0 && directPriorityTests.length === 0}>
                        <summary>
                          Chỉ import cùng file — ưu tiên thấp ({directLowAll.length}
                          {directLowCode.length > 0 && directLowTests.length > 0
                            ? `: ${directLowCode.length} mã nguồn, ${directLowTests.length} test`
                            : ''})
                        </summary>
                        <p className="repo-impact-low-hint">Các file dưới đây chỉ dùng hàm/lớp <strong>không hề bị sửa</strong> trong commit này nên rất ít khả năng bị ảnh hưởng (gom nhóm theo tên hàm/lớp để bạn quét nhanh trong 2 giây; bấm từng dòng để xem chi tiết).</p>
                        <div className="repo-low-symbol-groups">
                          {directLowGroups.map(([symbolGroup, items]) => (
                            <div key={symbolGroup} className="repo-low-symbol-bucket">
                              <div className="repo-low-symbol-head">
                                <span>Chỉ dùng <code>{symbolGroup}</code> (không bị sửa)</span>
                                <span className="repo-count-chip">{items.length} file</span>
                              </div>
                              <ul className="repo-low-compact-list">
                                {items.map(detail => {
                                  const savedAi = aiFor(detail.source_path, detail.path)
                                  return (
                                    <li key={detail.path} className="repo-low-compact-item">
                                      <button type="button" className="repo-low-compact-btn" onClick={() => setInspectedImpact(detail.path)}>
                                        <span className="repo-low-compact-top">
                                          <strong>{basenameOf(detail.path)}</strong>
                                          <span className={`impact-role-pill cat-${detail.role_category}`}>{detail.role_label}</span>
                                          {savedAi && <span className="impact-ai-saved-pill">✨ AI đã lưu</span>}
                                        </span>
                                        <span className="repo-low-compact-purpose">{detail.purpose_summary}</span>
                                        <code className="repo-impact-card-path">{detail.path}</code>
                                      </button>
                                    </li>
                                  )
                                })}
                              </ul>
                            </div>
                          ))}
                        </div>
                      </details>
                    )}
                  </div>
                ) : <p className="repo-impact-empty">{selectedUnsupported
                  ? 'File thuộc định dạng ngoài phạm vi phân tích đồ thị AST (hiện hỗ trợ Python .py và JavaScript/TypeScript .js, .jsx, .ts, .tsx); vẫn xem được Diff và nội dung ở trên.'
                  : `Chưa ghi nhận file nào import trực tiếp trong ${result.impact.coverage.analyzed_files.length} file đã phân tích. Điều này bình thường với file mới thêm, file cấu hình hoặc import động.`}</p>}
              </div>

              <div className="repo-impact-box">
                <h4>Ảnh hưởng qua nhiều bước ({indirectResolved.length}{myScopeActive && indirectResolved.length !== indirectItems.length ? `/${indirectItems.length}` : ''})</h4>
                {activeHubs.length > 0 && (
                  <div className="repo-hub-banner" role="region" aria-label="Bộ lọc cầu nối trung tâm">
                    <span className="repo-hub-banner-label">Cầu nối trung tâm (Hub) phát hiện:</span>
                    <small>File trung gian được nhiều nơi cùng import — thay đổi đi qua đây dễ kéo theo nhiều nhánh dù không chạm phần vừa sửa.</small>
                    <div className="repo-hub-chips">
                      {activeHubs.map(hub => {
                        const isHidden = hiddenHubs.includes(hub.path)
                        return (
                          <button
                            key={hub.path}
                            type="button"
                            className={`repo-hub-toggle${isHidden ? ' is-hidden' : ''}`}
                            aria-pressed={isHidden}
                            onClick={() => toggleHubFilter(hub.path)}
                            title={hub.summary}
                          >
                            {isHidden ? `Hiện nhánh qua ${basenameOf(hub.path)}` : `Ẩn nhánh qua ${basenameOf(hub.path)}`} ({hub.dependent_count})
                          </button>
                        )
                      })}
                    </div>
                    {hiddenIndirectCount > 0 && <small>Đang ẩn {hiddenIndirectCount} file lan truyền qua cầu nối đã chọn.</small>}
                  </div>
                )}
                {visibleIndirect.length > 0 ? (
                  <div className="repo-impact-groups">
                    {indirectAttention.length > 0 && (
                      <div className="repo-impact-group">
                        <h5 className="repo-impact-group-title">Cần theo dõi ({indirectAttention.length})</h5>
                        <ul>{indirectAttention.map(renderIndirectCard)}</ul>
                      </div>
                    )}
                    {indirectLow.length > 0 && (
                      <details className="repo-impact-low-group" open={indirectAttention.length === 0}>
                        <summary>Ít khả năng ảnh hưởng — đứt mạch Bước 1 / qua Hub ({indirectLow.length})</summary>
                        <p className="repo-impact-low-hint">Các chuỗi này đứt mạch ngay Bước 1 (chỉ dùng phần không đổi) hoặc đi qua cầu nối trung tâm. Bấm từng thẻ để kiểm tra Stepper chi tiết nếu cần.</p>
                        <ul>{indirectLow.map(renderIndirectCard)}</ul>
                      </details>
                    )}
                  </div>
                ) : indirectResolved.length > 0 ? (
                  <p className="repo-impact-empty">Toàn bộ {indirectResolved.length} file gián tiếp đang được ẩn theo bộ lọc cầu nối trung tâm phía trên.</p>
                ) : <p className="repo-impact-empty">{selectedUnsupported
                  ? 'File thuộc định dạng ngoài phạm vi phân tích đồ thị AST (hiện hỗ trợ Python .py và JavaScript/TypeScript .js, .jsx, .ts, .tsx); vẫn xem được Diff và nội dung ở trên.'
                  : 'Chưa có chuỗi lan truyền gián tiếp cho lựa chọn hiện tại.'}</p>}
              </div>
            </div>
            {fileClues.length > 0 && <div className="repo-clue-box" role="region" aria-label="Manh mối tham chiếu chưa phân giải">
              <h4>Manh mối tham chiếu chưa phân giải ({fileClues.length})</h4>
              <p>Các vị trí sau có nhắc tới tên module nhưng chưa nối chắc chắn được bằng phân tích tĩnh (ví dụ import động hoặc chuỗi tên).</p>
              <ul>{fileClues.slice(0, 8).map((clue, index) => <li key={`${clue.referencing_path}:${clue.line}:${index}`}><code>{clue.referencing_path}{clue.line ? `:${clue.line}` : ''}</code><span>{clue.reference} ({clue.reason})</span></li>)}</ul>
            </div>}
            {(relevantEdgeFacts.length > 0 || relatedProof.length > 0) && (
              <details className="repo-proof-details">
                <summary>
                  Bảng bằng chứng cạnh import ({relevantEdgeFacts.length > 0 ? relevantEdgeFacts.length : relatedProof.length} cạnh liên quan)
                </summary>
                <p className="repo-impact-low-hint">Chỉ hiển thị đúng các dòng <code>import</code> trực tiếp nối tới file đang chọn hoặc nằm trên chuỗi lan truyền thực tế (đã loại bỏ các cạnh import ngoài lề).</p>
                {relevantEdgeFacts.length > 0 ? (
                  <CompactEvidenceTable project={project} commit={fileCommit} facts={relevantEdgeFacts} />
                ) : (
                  relatedProof.slice(0, 20).map(proof => <ReadEvidence key={proof.id} project={project} evidence={proof} />)
                )}
              </details>
            )}
            </>
            )}
          </>}
        </section>
      </div>
      <FocusedImpactDiagram
        value={result}
        selected={selected}
        onSelectFile={path => {
          setSelected(path)
          setInspectedImpact(null)
        }}
        onInspectImpact={(sourcePath, targetPath) => {
          setSelected(sourcePath)
          setInspectedImpact(targetPath)
        }}
      />
      </>
      )}
        </>}
  </div>
}

export function RepositoryExperience({ embedded = false, archived = false, role = 'owner' }: { embedded?: boolean; archived?: boolean; role?: 'owner' | 'member' }) {
  const { projectId = '' } = useParams(), [params, setParams] = useSearchParams()
  const mode = sections.some(s => s.id === params.get('mode')) ? params.get('mode')! : 'architecture'
  const commit = params.get('commit') ?? ''
  const sync = useRepositorySync()
  const overview = sync?.overview ?? null
  const openPullRequests = overview?.open_pull_requests ?? []
  const activePr = openPullRequests.find(pr => pr.head_sha === commit) ?? null
  const remembered = useRef<Record<string, string>>({})
  useEffect(() => {
    if (mode !== 'architecture' && !commit && overview?.commits[0]) setParams(previous => { const next = new URLSearchParams(previous); next.set('commit', overview.commits[0]!.sha); return next }, { replace: true })
  }, [mode, commit, overview, setParams])
  function selectCommit(nextSha: string) {
    setParams(previous => { const next = new URLSearchParams(previous); next.set('commit', nextSha); next.delete('job'); next.delete('base'); next.delete('path'); next.delete('scope'); return next })
  }
  function changeMode(nextMode: string) {
    if (commit) remembered.current[mode] = commit
    setParams(previous => { const next = new URLSearchParams(previous); next.set('mode', nextMode); next.delete('scope'); next.delete('path'); next.delete('job'); next.delete('base'); next.delete('legacy'); if (nextMode === 'architecture') next.delete('commit'); else { const value = remembered.current[nextMode] || overview?.commits[0]?.sha; if (value) next.set('commit', value) }; return next })
  }
  if (params.get('legacy') === 'module' && commit) return <><FormNotice>Đây là sơ đồ module của phiên bản cũ, không phải kiến trúc theo vai trò.</FormNotice><LegacyDiagramWorkspace embedded={embedded} /></>
  return <section className="repository-experience">{!embedded && <><Link className="back-link" to={`/app/projects/${projectId}`}>← Về dự án</Link><h1>Khám phá dự án</h1></>}
    {!embedded && <nav className="repo-mode-tabs" aria-label="Khám phá dự án">{sections.map(item => <button type="button" key={item.id} aria-current={mode === item.id ? 'page' : undefined} onClick={() => changeMode(item.id)}><strong>{item.title}</strong><span>{item.help}</span></button>)}</nav>}
    {!embedded && <RepositorySyncBanner />}
    {mode === 'architecture' ? <><SystemArchitecture key={`${projectId}:${params.get("artifact_commit") ?? "current"}`} project={projectId} archived={archived} legacy={<ArchitecturePanel key={projectId} project={projectId} archived={archived} />} />{commit && <details><summary>Liên kết sơ đồ cũ</summary><p>Kiến trúc hiện tại dùng nhánh mặc định, độc lập với mã commit trong liên kết cũ.</p><button type="button" onClick={() => setParams(previous => { const next = new URLSearchParams(previous); next.set('legacy', 'module'); return next })}>Mở sơ đồ module đã ghim</button></details>}</>
      : mode === 'dependencies' ? (
        <ChangePanel
          key={`${projectId}:${commit}:${activePr?.base_sha ?? 'parent'}`}
          project={projectId}
          commit={/^[0-9a-f]{40}$/.test(commit) ? commit : ''}
          commits={overview?.commits ?? []}
          pullRequests={openPullRequests}
          activePr={activePr}
          archived={archived}
          role={role}
          onSelectCommit={selectCommit}
        />
      ) : /^[0-9a-f]{40}$/.test(commit) ? (
        <DirectoryBrowser
          key={`${projectId}:${commit}:structure`}
          project={projectId}
          commit={commit}
          commits={overview?.commits ?? []}
          pullRequests={openPullRequests}
          onSelectCommit={selectCommit}
        />
      ) : (
        <div className="repo-version-row">
          <strong>{overview?.full_name ?? 'Dự án đã chọn'}</strong>
          <CommitPicker
            key={commit}
            label={overview ? '10 phiên bản gần nhất' : 'Phiên bản đang xem (danh sách mới chưa sẵn sàng)'}
            value={commit}
            commits={overview?.commits ?? []}
            pullRequests={openPullRequests}
            onChange={selectCommit}
          />
        </div>
      )}
  </section>
}
