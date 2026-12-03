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
import { DiagramCanvas, type DiagramFlow } from './DiagramCanvas'
import { readDiagram } from './types'
import { exportDiagram, diagramSvg } from './exportDiagram'
import './repositoryExperience.css'
import { DirectoryBrowser } from './DirectoryBrowser'

type Job = components['schemas']['RepositoryJob']
type Overview = components['schemas']['RepositoryOverview']
type Artifact = components['schemas']['ArchitectureArtifact']
type Architecture = components['schemas']['ArchitectureView']
type Preview = components['schemas']['ArchitecturePreview']
type AiJob = components['schemas']['AiJob']
type Impact = components['schemas']['CommitImpact']
type Proof = components['schemas']['GraphEvidence']
type Source = components['schemas']['SourceRange']
const terminal = (job: Job) => ['completed', 'partial', 'failed', 'interrupted'].includes(job.status)
const explain = (error: unknown) => error instanceof Error ? error.message : 'Chưa kết nối được. Dữ liệu đã lưu vẫn được giữ.'
const noop = () => undefined
const sections = [{ id: 'architecture', title: 'Kiến trúc', help: 'Dự án hoạt động như thế nào?' }, { id: 'structure', title: 'Cấu trúc', help: 'Tìm thư mục và file' }, { id: 'dependencies', title: 'Thay đổi & ảnh hưởng', help: 'Commit này tác động tới đâu?' }]

function JobProgress({ project, value, onFinish }: { project: string; value: Job; onFinish: (job: Job) => void }) {
  const [job, setJob] = useState(value)
  const [error, setError] = useState('')
  const [epoch, setEpoch] = useState(0)
  const [resumeBusy, setResumeBusy] = useState(false)
  const resumeFlight = useRef(false)
  const reported = useRef('')
  const callback = useRef(onFinish)
  useEffect(() => { callback.current = onFinish }, [onFinish])
  useEffect(() => {
    let alive = true, busy = false
    async function poll() {
      if (busy) return
      busy = true
      try {
        const result = await productRequest<Job>(`/projects/${project}/analysis-jobs/${value.id}`)
        if (!alive) return
        setJob(result); setError('')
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
    try { const result = await productRequest<Job>(`/projects/${project}/analysis-jobs/${job.id}/resume`, 'POST', {}); setJob(result); setError(''); reported.current = ''; setEpoch(v => v + 1) }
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
  return <section className={`repo-semantic${expanded ? ' is-expanded' : ''}`}><div className="repo-diagram-actions"><span>{artifact.origin !== 'static' ? 'AI tổng hợp có bằng chứng' : 'Thông tin đọc trên máy'}</span><div><button type="button" onClick={() => void flow.current?.fitView({ padding: .2 })}>Vừa khung</button><button type="button" aria-pressed={expanded} onClick={() => setExpanded(v => !v)}>{expanded ? 'Thu gọn sơ đồ' : 'Mở rộng sơ đồ'}</button><details><summary>Xuất sơ đồ</summary><div className="repo-export-buttons">{(['svg', 'png', 'json'] as const).map(type => <button type="button" key={type} onClick={() => void download(type)}>{type.toUpperCase()}</button>)}<button type="button" onClick={() => window.print()}>In / PDF</button></div></details></div></div>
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

function ChangePanel({ project, commit, commits, archived }: { project: string; commit: string; commits: Overview['commits']; archived: boolean }) {
  const [params, setParams] = useSearchParams()
  const [base, setBase] = useState(params.get('base') ?? ''), [advanced, setAdvanced] = useState(params.has('base'))
  const [job, setJob] = useState<Job | null>(null), [result, setResult] = useState<Impact | null>(null), [error, setError] = useState(''), [busy, setBusy] = useState(false), [selected, setSelected] = useState('')
  const [fileQuery, setFileQuery] = useState(''), [fileFilter, setFileFilter] = useState<'all' | 'impacted' | 'unlinked' | 'test'>('all')
  const [fileSource, setFileSource] = useState<{ key: string; value: Source } | null>(null), [sourceBusy, setSourceBusy] = useState(false), [sourceError, setSourceError] = useState('')
  const flight = useRef(false)
  const acceptedJob = useRef('')
  const live = useRef(true), inputRevision = useRef(0)
  useEffect(() => { live.current = true; return () => { live.current = false } }, [])
  async function submit() {
    if (flight.current) return
    flight.current = true; setBusy(true); setError('')
    const started = inputRevision.current
    try {
      const value = await productRequest<Job>(`/projects/${project}/analysis-jobs`, 'POST', { operation: 'changes', commit, ...(advanced && base ? { base } : {}), idempotency_key: crypto.randomUUID() })
      if (!live.current || started !== inputRevision.current) return
      acceptedJob.current = value.id; setJob(value); setParams(previous => { const next = new URLSearchParams(previous); next.set('job', value.id); if (advanced && base) next.set('base', base); else next.delete('base'); return next }, { replace: true })
    } catch (cause) { if (live.current) setError(explain(cause)) } finally { flight.current = false; if (live.current) setBusy(false) }
  }
  useEffect(() => {
    const identity = params.get('job'); if (!identity) return
    let active = true
    productRequest<Job>(`/projects/${project}/analysis-jobs/${identity}`).then(value => { if (active && value.commit === commit && value.operation === 'changes' && (!params.has('base') || value.base === params.get('base'))) { acceptedJob.current = value.id; setJob(value) } }).catch(cause => { if (active) setError(explain(cause)) })
    return () => { active = false }
    // A keyed commit/base lifetime prevents old results appearing under new inputs.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [project, commit])
  async function complete(value: Job) {
    if (!value.result || !['completed', 'partial'].includes(value.status)) return
    try {
      const checked = await productRequest<Impact>(`/projects/${project}/analysis-jobs/${value.id}/impact`)
      if (acceptedJob.current !== value.id) return
      if (checked.target !== commit || checked.schema_version !== '1.0.0' || !Array.isArray(checked.changes) || !checked.impact) throw new Error('Kết quả không khớp phiên bản đã chọn.')
      setResult(checked)
    } catch (cause) { if (acceptedJob.current === value.id) setError(explain(cause)) }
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
  const isTestPath = (path: string) => /(?:^|\/)(?:tests?|__tests__)\/|(?:^|\/)test_[^/]+|\.(?:spec|test)\.[^/]+$/i.test(path)
  const filteredChanges = (result?.changes ?? []).filter(item => {
    if (fileQuery.trim() && !item.path.toLowerCase().includes(fileQuery.trim().toLowerCase())) return false
    const counts = itemImpactCount(item)
    if (fileFilter === 'impacted') return counts.direct + counts.indirect > 0
    if (fileFilter === 'unlinked') return counts.direct + counts.indirect === 0
    if (fileFilter === 'test') return isTestPath(item.path)
    return true
  })
  const impactedFileCount = (result?.changes ?? []).filter(item => { const c = itemImpactCount(item); return c.direct + c.indirect > 0 }).length
  const fallbackImpact = (kind: 'direct' | 'indirect') =>
    (result?.impact[kind] ?? []).filter(path => !selected || result?.impact.paths[path]?.[0] === selected || path === selected)
  const directItems = selectedChange?.direct_dependents?.length ? selectedChange.direct_dependents : fallbackImpact('direct')
  const indirectItems = selectedChange?.indirect_dependents?.length ? selectedChange.indirect_dependents : fallbackImpact('indirect')
  const selectedUnsupported = !!selected && (
    (result?.impact.coverage.unsupported_files ?? []).includes(selected) || !/\.(?:py|js)$/i.test(selected)
  )
  const fileClues = (result?.unresolved_clues ?? []).filter(clue => !selected || clue.changed_path === selected)
  const matchedRoot = result?.source_roots?.find(r => selected === r || selected.startsWith(`${r}/`))
  const relatedProof = result?.evidence.filter(p => !selected || p.path === selected || directItems.includes(p.path) || result.impact.paths[selected]?.includes(p.path)) ?? []
  const symbolActionLabel: Record<string, string> = { added: 'Thêm mới', modified: 'Sửa', deleted: 'Xóa' }
  return <div className="repo-changes"><div className="repo-section-intro"><div><p className="repo-eyebrow">KIỂM TRA THAY ĐỔI</p><h2>Thay đổi & ảnh hưởng</h2><p>Chọn một commit để biết file nào đã đổi, nội dung thay đổi bên trong và những phần nào có thể cần kiểm tra lại.</p></div></div><section className="repo-comparison"><p>So với phiên bản ngay trước commit này. Commit gộp nhánh mặc định dùng phiên bản cha thứ nhất.</p><details open={advanced} onToggle={e => { if (e.currentTarget.open !== advanced) { const open = e.currentTarget.open; inputRevision.current += 1; acceptedJob.current = ''; setAdvanced(open); setJob(null); setResult(null); if (!open) setParams(previous => { const next = new URLSearchParams(previous); next.delete('job'); next.delete('base'); return next }, { replace: true }) } }}><summary>Chọn mốc so sánh khác</summary><CommitPicker label="Phiên bản trước" value={base} commits={commits} disabled={busy} onChange={value => { inputRevision.current += 1; acceptedJob.current = ''; setBase(value); setResult(null); setJob(null); setParams(previous => { const next = new URLSearchParams(previous); next.delete('job'); return next }, { replace: true }) }} /></details><button type="button" className="primary-button" disabled={!commit || busy || archived || (advanced && (!base || base === commit))} onClick={() => void submit()}>{busy ? 'Đang tiếp nhận…' : 'Xem thay đổi và ảnh hưởng'}</button></section>
    {error && <FormNotice error>{error}</FormNotice>}{job && <JobProgress key={job.id} project={project} value={job} onFinish={value => void complete(value)} />}
    {result && <><p className="repo-pair">{result.base ? result.base.slice(0, 10) : 'Trước commit đầu tiên'} → {result.target.slice(0, 10)}{result.merge_commit && result.first_parent ? ' · So với cha thứ nhất của commit gộp nhánh' : ''}{result.source_roots?.length ? ` · Gốc mã nguồn: ${result.source_roots.join(', ')}` : ''}</p><div className="repo-impact-stats"><div><strong>{result.changes.length}</strong><span>file thay đổi</span></div><div><strong>{result.impact.direct.length}</strong><span>có thể ảnh hưởng trực tiếp</span></div><div><strong>{result.impact.indirect.length}</strong><span>có thể ảnh hưởng qua nhiều bước</span></div></div>
      {result.impact.coverage.status === 'partial' && <FormNotice>Chưa đủ dữ liệu để kết luận toàn bộ ảnh hưởng. Xem phạm vi đã phân tích ở dưới.</FormNotice>}
      <div className="repo-change-grid">
        <section className="repo-change-sidebar">
          <div className="repo-change-sidebar-head"><h3>File đã thay đổi</h3><span className="repo-count-chip">{filteredChanges.length}/{result.changes.length}</span></div>
          <input type="search" className="repo-change-search" aria-label="Tìm trong danh sách file thay đổi" placeholder="Tìm theo tên file hoặc thư mục…" value={fileQuery} onChange={e => setFileQuery(e.target.value)} />
          <div className="repo-change-filters" role="group" aria-label="Lọc file đã thay đổi">
            {([['all', 'Tất cả'], ['impacted', `Có ảnh hưởng (${impactedFileCount})`], ['unlinked', '0 liên kết'], ['test', 'Test']] as const).map(([key, label]) => (
              <button key={key} type="button" aria-pressed={fileFilter === key} onClick={() => setFileFilter(key)}>{label}</button>
            ))}
          </div>
          <ul className="repo-change-list">{filteredChanges.length === 0 ? <li className="repo-empty-row">Không có file nào khớp bộ lọc hiện tại.</li> : filteredChanges.map(item => {
            const counts = itemImpactCount(item)
            const hasImpact = counts.direct + counts.indirect > 0
            return <li key={item.path}><button type="button" aria-pressed={selected === item.path} onClick={() => { setSelected(item.path); setSourceError('') }}>
              <span className="repo-change-row-top"><span className={`repo-change-badge ${item.change}`}>{({ added: 'Thêm', modified: 'Sửa', deleted: 'Xóa' })[item.change]}</span><code>{item.path}</code></span>
              <span className="repo-change-row-meta"><span className={hasImpact ? 'is-impacted' : ''}>{hasImpact ? `${counts.direct} trực tiếp${counts.indirect ? ` · ${counts.indirect} gián tiếp` : ''}` : '0 liên kết tĩnh'}</span>{item.added_lines != null && item.removed_lines != null && <span className="repo-line-delta">+{item.added_lines} −{item.removed_lines}</span>}</span>
            </button></li>
          })}</ul>
        </section>
        <section className="repo-change-detail">
          <div className="repo-change-detail-head">
            <h3>{selected || 'Chọn file để đọc nội dung thay đổi & ảnh hưởng'}</h3>
            {selected && <div className="repo-change-detail-bar">
              <div className="repo-change-detail-badges">
                {selectedChange && <span className={`repo-change-badge ${selectedChange.change}`}>{({ added: 'Thêm mới', modified: 'Đã sửa', deleted: 'Đã xóa' })[selectedChange.change]}</span>}
                {selectedChange?.added_lines != null && selectedChange?.removed_lines != null && <span className="repo-count-chip">+{selectedChange.added_lines} / −{selectedChange.removed_lines} dòng</span>}
                {matchedRoot && <span className="repo-root-chip">Đã nhận diện gốc {matchedRoot}/</span>}
              </div>
              <div className="repo-change-detail-actions">
                <button type="button" disabled={sourceBusy} onClick={() => void loadSelectedFile()}>{sourceBusy ? 'Đang đọc…' : fileSource?.key === sourceKey ? 'Ẩn nội dung file' : 'Xem toàn bộ file'}</button>
                {selectedChange?.change !== 'deleted' && <Link className="primary-button" to={`/app/projects/${project}/what-if?commit=${result.target}&path=${encodeURIComponent(selected)}`}>Thử What-if →</Link>}
              </div>
            </div>}
          </div>
          {sourceError && <FormNotice error>{sourceError}</FormNotice>}
          {fileSource?.key === sourceKey && <pre className="repo-file-source-preview" tabIndex={0} aria-label={`Nội dung ${selected}`}><code>{fileSource.value.content}</code></pre>}
          {selectedChange && <section className="repo-diff-card" aria-label="Nội dung vừa thay đổi trong file">
            <div className="repo-diff-head"><h4>1. Nội dung vừa thay đổi trong file</h4><span>{selectedChange.changed_symbols?.length ? `${selectedChange.changed_symbols.length} symbol tác động` : ({ added: 'File mới thêm vào dự án', modified: 'Nội dung file đã thay đổi', deleted: 'File đã bị xóa ở phiên bản mới' })[selectedChange.change]}</span></div>
            {(selectedChange.changed_symbols?.length ?? 0) > 0 && <ul className="repo-symbol-chips">{selectedChange.changed_symbols!.map(sym => <li key={`${sym.kind}:${sym.name}`} className={`sym-${sym.change}`}><code>{sym.kind === 'class' ? 'C' : 'ƒ'} {sym.name}</code><span>{symbolActionLabel[sym.change]}{sym.line_start ? ` · dòng ${sym.line_start}${sym.line_end && sym.line_end !== sym.line_start ? `–${sym.line_end}` : ''}` : ''}</span></li>)}</ul>}
            {(selectedChange.diff_excerpt?.length ?? 0) > 0 ? <details open className="repo-diff-details"><summary>Xem diff thay đổi ({selectedChange.diff_excerpt!.length} dòng{selectedChange.diff_truncated ? ' · đã cắt gọn' : ''})</summary><pre className="repo-diff-lines" tabIndex={0}>{selectedChange.diff_excerpt!.map((line, index) => <span key={index} className={line.startsWith('+') ? 'diff-add' : line.startsWith('-') ? 'diff-del' : line.startsWith('@@') ? 'diff-hunk' : 'diff-ctx'}>{line}</span>)}</pre></details>
              : <p className="repo-diff-empty">{selectedChange.diff_truncated ? 'Ẩn preview diff vì nội dung chứa chuỗi giống bí mật/token hoặc vượt giới hạn hiển thị.' : 'Chưa có preview diff văn bản cho file này (file nhị phân, ngoài phạm vi đọc hoặc dữ liệu cũ trước nâng cấp).'}</p>}
          </section>}
          <p className="repo-impact-disclaimer">Các file bên dưới có quan hệ sử dụng với phần đã đổi. Đây là gợi ý kiểm tra, chưa phải lỗi đã xác nhận.</p>
          <div className="repo-impact-columns">
            {([['direct', 'Ảnh hưởng trực tiếp', directItems], ['indirect', 'Ảnh hưởng qua nhiều bước', indirectItems]] as const).map(([kind, heading, list]) => <div key={kind} className="repo-impact-box">
              <h4>{heading} ({list.length})</h4>
              {list.length > 0 ? <ul>{list.map(path => <li key={path}><button type="button" onClick={() => setSelected(path)}>{path}</button><p className="repo-impact-path">{result.impact.paths[path]?.join(' → ') ?? (selected && kind === 'direct' ? `${selected} → ${path}` : path)}</p></li>)}</ul>
                : <p className="repo-impact-empty">{selectedUnsupported
                  ? 'File thuộc định dạng ngoài phạm vi phân tích đồ thị AST (hiện hỗ trợ Python .py và JavaScript .js); vẫn xem được Diff và nội dung ở trên.'
                  : kind === 'direct'
                    ? `Chưa ghi nhận module nào import trực tiếp trong ${result.impact.coverage.analyzed_files.length} file đã phân tích tĩnh. Điều này bình thường với file mới thêm, entrypoint hoặc import động.`
                    : 'Chưa có chuỗi lan truyền gián tiếp cho lựa chọn hiện tại.'}</p>}
            </div>)}
          </div>
          {fileClues.length > 0 && <div className="repo-clue-box" role="region" aria-label="Manh mối tham chiếu chưa phân giải">
            <h4>Manh mối tham chiếu chưa phân giải ({fileClues.length})</h4>
            <p>Các vị trí sau có nhắc tới tên module trong danh sách chưa phân giải — tách riêng vì chưa xác nhận đầy đủ bằng đồ thị AST tĩnh.</p>
            <ul>{fileClues.slice(0, 8).map((clue, index) => <li key={`${clue.referencing_path}:${clue.line}:${index}`}><code>{clue.referencing_path}{clue.line ? `:${clue.line}` : ''}</code><span>{clue.reference} ({clue.reason})</span></li>)}</ul>
          </div>}
          <details className="repo-proof-details"><summary>Bằng chứng liên quan ({relatedProof.length})</summary>{relatedProof.length > 0 ? relatedProof.slice(0, 20).map(proof => <ReadEvidence key={proof.id} project={project} evidence={proof} />) : <p className="repo-impact-empty">Chưa có cạnh import bằng chứng trực tiếp cho file đang chọn.</p>}</details>
        </section>
      </div><ImpactDiagram value={result} selected={selected} onSelect={setSelected} />
        <details className="repo-limitations"><summary>Phạm vi đã phân tích và giới hạn</summary><p>{result.impact.coverage.analyzed_files.length} file phân tích được; {result.impact.coverage.unparsed_files.length} file chưa đọc được cú pháp; {result.impact.unknown_changed_count} file thay đổi ngoài phạm vi tính ảnh hưởng.</p><ul>{result.limitations.map((item, i) => <li key={i}>{item}</li>)}</ul><Link to={`/app/projects/${project}?legacy=code&commit=${result.target}`}>Nâng cao: xem hàm, lời gọi và ghi chú →</Link></details></>}
  </div>
}

function ImpactDiagram({ value, selected, onSelect }: { value: Impact; selected: string; onSelect: (path: string) => void }) {
  const { projectId = '' } = useParams()
  const [loaded, setLoaded] = useState<{ key: string; doc: ReturnType<typeof readDiagram> } | null>(null), [error, setError] = useState('')
  const [proofEdge, setProofEdge] = useState('')
  const commit = value.changes.some(c => c.path === selected && c.change === 'deleted') && value.base ? value.base : value.target
  const key = `${commit}:${selected}`
  useEffect(() => {
    if (!selected) return
    let active = true
    productRequest<components['schemas']['DiagramDocument']>(`/projects/${projectId}/diagrams/${commit}`, 'POST', { mode: 'dependencies', focus: selected, direction: 'dependents', depth: 10 }).then(raw => { if (active) { setLoaded({ key, doc: readDiagram(raw, commit, 'dependencies') }); setError('') } }).catch(() => { if (active) setError('File này chưa có đủ dữ liệu để dựng sơ đồ mã trong phạm vi đã phân tích.') })
    return () => { active = false }
  }, [projectId, commit, selected, key])
  const doc = selected ? loaded?.key === key ? loaded.doc : null : readDiagram(value.diagram, value.diagram.commit, 'dependencies')
  const edge = doc?.edges.find(item => item.id === proofEdge)
  const from = doc?.nodes.find(node => node.id === edge?.source)?.path
  const to = doc?.nodes.find(node => node.id === edge?.target)?.path
  function choose(path: string, identity = '') { if (doc?.edges.some(e => e.id === identity)) setProofEdge(identity); else { setProofEdge(''); onSelect(path) } }
  return <section className="repo-impact-diagram"><h3>Sơ đồ những phần liên quan</h3><p>Mũi tên đi từ file sử dụng đến file được sử dụng. Ảnh hưởng được lần ngược từ file thay đổi. Nét liền: trực tiếp; nét đứt: qua nhiều bước.</p>{commit !== value.target && <p>Đang xem bằng chứng ở phiên bản trước vì file đã bị xóa.</p>}{doc ? <><div className="repo-semantic-canvas"><DiagramCanvas value={doc} selected={selected} expanded={[]} activeStep={null} onChoose={choose} onExpand={noop} onInit={noop} onMove={noop} camera={null} impactDistance={Object.fromEntries(Object.entries(value.impact.paths).map(([path, chain]) => [path, chain.length - 1]))} /></div><details><summary>Danh sách quan hệ — dùng bàn phím</summary><ul>{doc.edges.slice(0, 100).map(item => <li key={item.id}><button type="button" onClick={() => setProofEdge(item.id)}>{doc.nodes.find(n => n.id === item.source)?.label} → {doc.nodes.find(n => n.id === item.target)?.label}</button></li>)}</ul>{doc.edges.length > 100 && <p>Đang liệt kê 100/{doc.edges.length} quan hệ hiển thị.</p>}</details>{edge && <div className="repo-impact-reason"><h4>Vì sao hai file liên quan?</h4><p><code>{from}</code> sử dụng <code>{to}</code>. Nếu <code>{to}</code> thay đổi, <code>{from}</code> có thể cần kiểm tra lại.</p>{edge.evidence.map(item => <ReadEvidence key={item.id} project={projectId} evidence={item} />)}</div>}</> : <p role="status">{error || 'Đang mở sơ đồ của file đã chọn…'}</p>}</section>
}

export function RepositoryExperience({ embedded = false, archived = false }: { embedded?: boolean; archived?: boolean }) {
  const { projectId = '' } = useParams(), [params, setParams] = useSearchParams()
  const mode = sections.some(s => s.id === params.get('mode')) ? params.get('mode')! : 'architecture'
  const commit = params.get('commit') ?? ''
  const sync = useRepositorySync()
  const overview = sync?.overview ?? null
  const remembered = useRef<Record<string, string>>({})
  useEffect(() => {
    if (mode !== 'architecture' && !commit && overview?.commits[0]) setParams(previous => { const next = new URLSearchParams(previous); next.set('commit', overview.commits[0]!.sha); return next }, { replace: true })
  }, [mode, commit, overview, setParams])
  function changeMode(nextMode: string) {
    if (commit) remembered.current[mode] = commit
    setParams(previous => { const next = new URLSearchParams(previous); next.set('mode', nextMode); next.delete('scope'); next.delete('path'); next.delete('job'); next.delete('base'); next.delete('legacy'); if (nextMode === 'architecture') next.delete('commit'); else { const value = remembered.current[nextMode] || overview?.commits[0]?.sha; if (value) next.set('commit', value) }; return next })
  }
  if (params.get('legacy') === 'module' && commit) return <><FormNotice>Đây là sơ đồ module của phiên bản cũ, không phải kiến trúc theo vai trò.</FormNotice><LegacyDiagramWorkspace embedded={embedded} /></>
  return <section className="repository-experience">{!embedded && <><Link className="back-link" to={`/app/projects/${projectId}`}>← Về dự án</Link><h1>Khám phá dự án</h1></>}
    {!embedded && <nav className="repo-mode-tabs" aria-label="Khám phá dự án">{sections.map(item => <button type="button" key={item.id} aria-current={mode === item.id ? 'page' : undefined} onClick={() => changeMode(item.id)}><strong>{item.title}</strong><span>{item.help}</span></button>)}</nav>}
    {!embedded && <RepositorySyncBanner />}
    {mode === 'architecture' ? <><SystemArchitecture key={`${projectId}:${params.get("artifact_commit") ?? "current"}`} project={projectId} archived={archived} legacy={<ArchitecturePanel key={projectId} project={projectId} archived={archived} />} />{commit && <details><summary>Liên kết sơ đồ cũ</summary><p>Kiến trúc hiện tại dùng nhánh mặc định, độc lập với mã commit trong liên kết cũ.</p><button type="button" onClick={() => setParams(previous => { const next = new URLSearchParams(previous); next.set('legacy', 'module'); return next })}>Mở sơ đồ module đã ghim</button></details>}</>
      : <><div className="repo-version-row"><strong>{overview?.full_name ?? 'Dự án đã chọn'}</strong><CommitPicker key={commit} label={overview ? '10 phiên bản gần nhất' : 'Phiên bản đang xem (danh sách mới chưa sẵn sàng)'} value={commit} commits={overview?.commits ?? []} onChange={value => setParams(previous => { const next = new URLSearchParams(previous); next.set('commit', value); next.delete('job'); next.delete('path'); next.delete('scope'); return next })} /></div>{/^[0-9a-f]{40}$/.test(commit) ? mode === 'structure' ? <DirectoryBrowser key={`${projectId}:${commit}:structure`} project={projectId} commit={commit} /> : <ChangePanel key={`${projectId}:${commit}:${params.get('base') ?? 'parent'}`} project={projectId} commit={commit} commits={overview?.commits ?? []} archived={archived} /> : <p>Chọn một phiên bản để bắt đầu.</p>}</>}
  </section>
}
