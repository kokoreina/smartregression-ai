import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import type { components } from '../../../types/generated'
import { productRequest } from '../../auth/authClient'
import { FormNotice } from '../../auth/AuthViews'
import { Notes } from '../Notes'
import { Assistance } from '../Assistance'
import { ImpactOverview } from '../ImpactOverview'
import { CoverageDetails } from '../CoverageDetails'
import { DiagramCanvas, type DiagramFlow } from './DiagramCanvas'
import { diagramSvg, exportDiagram } from './exportDiagram'
import { defaultQuery, modes, readDiagram, type Camera, type Diagram, type Mode, type Proof, type Query, type SavedState } from './types'
import './diagrams.css'

type Overview = components['schemas']['RepositoryOverview']
type Impact = components['schemas']['ImpactSummary']
type Source = components['schemas']['SourceRange']

function message(cause: unknown): string { return cause instanceof Error ? cause.message : 'Không thể đọc dữ liệu sơ đồ.' }
const duration = () => matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 180

function Inspector({ project, commit, path, proof, document, onChoose, prepare }: {
  project: string; commit: string; path: string; proof: Proof | null; document: Diagram;
  onChoose: (path: string) => void; prepare: () => void;
}) {
  const [impact, setImpact] = useState<Impact | null>(null)
  const [source, setSource] = useState<Source | null>(null)
  const [error, setError] = useState('')
  const [reading, setReading] = useState(false)
  const node = document.nodes.find(n => n.path === path)
  const folder = node?.kind === 'module' || node?.kind === 'directory' || node?.kind === 'repository'
  const linkOnly = node?.kind === 'symlink' || node?.kind === 'submodule'
  const base = `/projects/${project}/snapshots/${commit}`
  useEffect(() => {
    if (!path || folder || document.mode === 'structure') return
    let active = true
    productRequest<Impact>(`${base}/impact?path=${encodeURIComponent(path)}`).then(value => { if (active) setImpact(value) }).catch(cause => { if (active) setError(message(cause)) })
    return () => { active = false }
  }, [base, path, folder, document.mode])
  async function readSource() {
    setReading(true); setError('')
    try {
      const start = proof?.line_start ?? 1, end = Math.min(start + 99, proof?.line_end ?? start + 99)
      const value = await productRequest<Source>(`${base}/source?path=${encodeURIComponent(path)}&start=${start}&end=${end}`)
      if (value.commit === commit && value.path === path) setSource(value)
    } catch (cause) { setError(message(cause)) }
    finally { setReading(false) }
  }
  return <aside className="sr-diagram-inspector" aria-label="Chi tiết thành phần"><p className="sr-diagram-eyebrow">CHI TIẾT</p><h3>{path ? 'Chi tiết và bằng chứng' : 'Khám phá sơ đồ'}</h3>
    {path ? <><code className="sr-selected-path">{path}</code><p className="sr-subtle">Commit {commit.slice(0, 12)}</p>
      {proof && <p className="sr-evidence-caption">{proof.kind === 'metadata' ? 'Bằng chứng cây Git' : `Bằng chứng trong mã nguồn · dòng ${proof.line_start}–${proof.line_end}`}</p>}
      {folder ? <><p>{node.member_count} file trong nhóm. Mở nhóm để khám phá thành phần bên trong.</p><ul className="sr-member-list">{node.members.slice(0, 25).map(member => <li key={member}><button type="button" onClick={() => onChoose(member)}>{member}</button></li>)}</ul>{node.members.length > 25 && <p>Đang liệt kê 25/{node.members.length} file.</p>}</>
        : <>{linkOnly && <p>Đây là {node?.kind === 'symlink' ? 'liên kết tượng trưng' : 'submodule'}. Chỉ hiển thị thông tin dự án Git, không truy cập đích.</p>}<button type="button" onClick={() => void readSource()} disabled={reading || linkOnly}>{reading ? 'Đang đọc…' : 'Mở nội dung và bằng chứng'}</button>{document.mode === 'structure' && !linkOnly && <button type="button" onClick={prepare}>Đọc nội dung file</button>}
          {source && <pre className="sr-source" tabIndex={0} aria-label={`Source ${path} dòng ${source.line_start}–${source.line_end}`}><code>{source.content}</code></pre>}
          {impact && <ImpactOverview value={impact} onChoose={onChoose} />}
          {document.mode !== 'structure' && <><Link to={`/app/projects/${project}/what-if?commit=${commit}&path=${encodeURIComponent(path)}`}>Thử thay đổi file này →</Link><Notes key={`${commit}:${path}`} projectId={project} commit={commit} path={path} /></>}</>}
    </> : <><p>Chọn một thành phần hoặc mũi tên để xem vị trí và bằng chứng.</p><p>Dùng nút + để mở nhánh. Tìm kiếm và danh sách bên trái cũng hỗ trợ bàn phím.</p></>}
    {error && <FormNotice error>{error}</FormNotice>}
  </aside>
}

export function DiagramModeView({ project, commit, mode }: { project: string; commit: string; mode: Mode }) {
  const [params, setParams] = useSearchParams()
  const [query, setQuery] = useState<Query>(() => ({ ...defaultQuery(mode), scope: params.get('scope') ?? '' }))
  const [selected, setSelected] = useState(params.get('path') ?? '')
  const [selectedEdge, setSelectedEdge] = useState('')
  const [search, setSearch] = useState('')
  const [loaded, setLoaded] = useState(false)
  const [document, setDocument] = useState<Diagram | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [preparing, setPreparing] = useState(false)
  const [notice, setNotice] = useState('')
  const [refresh, setRefresh] = useState(0)
  const [expandedCanvas, setExpandedCanvas] = useState(false)
  const [panel, setPanel] = useState('canvas')
  const [step, setStep] = useState<number | null>(null)
  const [playing, setPlaying] = useState(false)
  const [camera, setCamera] = useState<Camera | null>(null)
  const flow = useRef<DiagramFlow | null>(null)
  const version = useRef(-1)
  const saveFlight = useRef(false)
  const pending = useRef('')
  const saved = useRef('')
  const active = useRef(true)
  const generation = useRef(0)
  const prepareFlight = useRef(false)
  const queryText = JSON.stringify(query)
  const base = `/projects/${project}/diagrams/${commit}`
  const currentScope = `${project}:${commit}:${mode}:${queryText}`
  const [loadedScope, setLoadedScope] = useState('')
  const current = loadedScope === currentScope ? document : null
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches

  useEffect(() => {
    active.current = true
    productRequest<SavedState | null>(`${base}/state/${mode}`).then(value => {
      if (!active.current) return
      version.current = value?.version ?? 0
      if (value && value.query.mode === mode) {
        setQuery({ ...value.query, ...(params.has('scope') ? { scope: params.get('scope') ?? '' } : {}) }); setSearch(value.query.search ?? '')
        if (!params.has('path')) setSelected(value.selected)
        if (!params.has('scope') && !params.has('path')) setCamera(value.camera ?? null)
      }
    }).catch(() => { if (active.current) setNotice('Chưa đọc được vị trí đã lưu; vẫn có thể khám phá. Tải lại để kết nối lưu trạng thái.') })
      .finally(() => { if (active.current) setLoaded(true) })
    return () => { active.current = false; generation.current += 1 }
    // Identity is the keyed lifetime; explicit URL choices win over saved state.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [base, mode])

  useEffect(() => {
    if (!loaded) return
    let cancelled = false
    const id = ++generation.current
    const timer = window.setTimeout(() => {
      setBusy(true); setError(''); setStep(null); setPlaying(false)
      productRequest<Diagram>(base, 'POST', JSON.parse(queryText)).then(value => {
        if (cancelled || id !== generation.current) return
        setDocument(readDiagram(value, commit, mode)); setLoadedScope(currentScope)
      }).catch(cause => { if (!cancelled && id === generation.current) setError(message(cause)) })
        .finally(() => { if (!cancelled && id === generation.current) setBusy(false) })
    }, 120)
    return () => { cancelled = true; window.clearTimeout(timer) }
  }, [loaded, base, commit, mode, queryText, currentScope, refresh])

  const stateText = JSON.stringify({ query, selected, camera })
  useEffect(() => {
    if (!loaded || !current || version.current < 0) return
    pending.current = stateText
    let timer: number
    async function flush() {
      if (saveFlight.current || !active.current || version.current < 0 || pending.current === saved.current) return
      const text = pending.current
      saveFlight.current = true
      try {
        const result = await productRequest<SavedState>(`${base}/state/${mode}`, 'PUT', { ...JSON.parse(text), version: version.current })
        version.current = result.version; saved.current = text
        if (active.current) setNotice('Đã lưu vị trí sơ đồ.')
      } catch (cause) { if (active.current) { version.current = -1; setNotice(`${message(cause)} Vị trí hiện tại chưa bị ghi đè; tải lại để tiếp tục lưu.`) } }
      finally { saveFlight.current = false; if (active.current && pending.current !== saved.current && version.current >= 0) timer = window.setTimeout(() => void flush(), 1000) }
    }
    timer = window.setTimeout(() => void flush(), 1000)
    return () => window.clearTimeout(timer)
  }, [base, mode, stateText, loaded, current])

  const choose = useCallback((path: string, edgeId = '') => {
    setSelected(path); setSelectedEdge(edgeId); setPanel('details')
    setParams(previous => { const next = new URLSearchParams(previous); if (path) next.set('path', path); else next.delete('path'); return next }, { replace: true })
  }, [setParams])
  const expand = useCallback((path: string) => {
    setCamera(null)
    setQuery(previous => mode === 'structure' ? { ...previous, expanded: previous.expanded?.includes(path) ? previous.expanded.filter(p => p !== path && !p.startsWith(path + '/')) : [...(previous.expanded ?? []), path] } : { ...previous, scope: path, focus: '' })
    if (mode !== 'structure') setParams(previous => { const next = new URLSearchParams(previous); next.set('scope', path); return next }, { replace: true })
  }, [mode, setParams])
  const setScope = (scope: string) => {
    setCamera(null); setSelected(''); setQuery(previous => ({ ...previous, scope, focus: '', expanded: [] }))
    setParams(previous => { const next = new URLSearchParams(previous); next.set('scope', scope); next.delete('path'); return next }, { replace: true })
  }
  useEffect(() => {
    if (!playing || step === null || !current) return
    const timer = window.setTimeout(() => { if (step + 1 < current.steps.length) setStep(step + 1); else setPlaying(false) }, 2500)
    return () => window.clearTimeout(timer)
  }, [playing, step, current])
  useEffect(() => {
    if (step === null || !current?.steps[step]) return
    void flow.current?.fitView({ nodes: current.steps[step]!.node_ids.map(id => ({ id })), padding: .5, duration: duration(), maxZoom: 1.1 })
  }, [step, current])

  async function prepare() {
    if (prepareFlight.current) return
    prepareFlight.current = true; setPreparing(true); setError('')
    try {
      await productRequest(`/projects/${project}/snapshots`, 'POST', { commit })
      if (active.current) { setRefresh(value => value + 1); setNotice("Dữ liệu phiên bản đã sẵn sàng. Chọn Kiến trúc hoặc Phụ thuộc để khám phá.") }
    } catch (cause) { if (active.current) setError(message(cause)) }
    finally { prepareFlight.current = false; if (active.current) setPreparing(false) }
  }
  async function download(format: 'svg' | 'png' | 'json') {
    if (!current) return
    try { await exportDiagram(current, format) } catch (cause) { setError(message(cause)) }
  }
  const proof = current?.edges.find(e => e.id === selectedEdge)?.evidence.find(p => p.path === selected) ?? current?.nodes.find(n => n.id === selectedEdge.replace(/^node:/, ''))?.evidence[0] ?? current?.nodes.find(n => n.path === selected)?.evidence[0] ?? null
  const printSvg = useMemo(() => current ? `data:image/svg+xml;charset=utf-8,${encodeURIComponent(diagramSvg(current))}` : '', [current])
  const selectedItem = current?.nodes.find(n => n.path === selected)

  return <div className={`sr-diagrams${expandedCanvas ? ' is-expanded' : ''}`}>
    <div className="sr-diagram-toolbar"><nav className="sr-diagram-breadcrumb" aria-label="Phạm vi sơ đồ"><button type="button" onClick={() => setScope('')}>Dự án</button>{(query.scope ?? '').split('/').filter(Boolean).map((part, index, parts) => <span key={index}> / <button type="button" onClick={() => setScope(parts.slice(0, index + 1).join('/'))}>{part}</button></span>)}</nav>
      <div className="sr-diagram-actions"><button type="button" disabled={!current} onClick={() => void flow.current?.fitView({ padding: .2, duration: duration() })}>Vừa khung</button><button type="button" aria-pressed={expandedCanvas} onClick={() => setExpandedCanvas(v => !v)}>{expandedCanvas ? 'Khôi phục bố cục' : 'Mở rộng sơ đồ'}</button><details className="sr-export-menu"><summary>Xuất sơ đồ</summary><div><button type="button" disabled={!current} onClick={() => void download('svg')}>SVG</button><button type="button" disabled={!current} onClick={() => void download('png')}>PNG</button><button type="button" disabled={!current} onClick={() => void download('json')}>JSON</button><button type="button" disabled={!current} onClick={() => window.print()}>In / PDF</button></div></details></div>
    </div>
    <div className="sr-diagram-filters"><form onSubmit={event => { event.preventDefault(); setCamera(null); setQuery(previous => ({ ...previous, search })) }}><label htmlFor="diagram-search">Tìm trong sơ đồ</label><div><input id="diagram-search" type="search" placeholder="Tìm theo tên hoặc đường dẫn…" value={search} onChange={e => setSearch(e.target.value)} maxLength={120} /><button type="submit">Tìm</button></div></form>
      {mode === 'structure' ? <label>Hướng cây<select value={query.orientation} onChange={e => { setCamera(null); setQuery(p => ({ ...p, orientation: e.target.value as Query['orientation'] })) }}><option value="down">Từ trên xuống</option><option value="right">Từ trái sang</option></select></label>
        : <><label>Quan hệ<select value={query.relation} onChange={e => setQuery(p => ({ ...p, relation: e.target.value as Query['relation'] }))}><option value="imports">Imports</option><option value="calls">Lời gọi tĩnh</option></select></label><label>Hướng quan hệ<select value={query.direction} onChange={e => setQuery(p => ({ ...p, direction: e.target.value as Query['direction'] }))}><option value="both">Cả hai chiều</option><option value="dependencies">Thành phần này sử dụng</option><option value="dependents">Thành phần sử dụng nó</option></select></label><label>Số bước liên quan<select value={query.depth} onChange={e => setQuery(p => ({ ...p, depth: Number(e.target.value) }))}>{[1, 2, 3, 5, 10].map(n => <option key={n} value={n}>{n}</option>)}</select></label><button type="button" disabled={!selected || selectedItem?.kind === 'module'} onClick={() => { setCamera(null); setQuery(p => ({ ...p, focus: selected })) }}>Chỉ xem phần đã chọn</button>{query.focus && <button type="button" onClick={() => setQuery(p => ({ ...p, focus: '' }))}>Xem lại toàn bộ</button>}</>}
    </div>
    {error && <FormNotice error>{error} <button type="button" onClick={() => setRefresh(v => v + 1)}>Thử lại</button></FormNotice>}
    {(!loaded || busy) && <p role="status" className="sr-diagram-loading"><span className="loading-indicator" />{mode === 'structure' ? 'Đang mở cây thư mục…' : 'Đang gom nhóm và bố trí sơ đồ…'}</p>}
    {!current && loaded && !busy && <div className="sr-diagram-empty"><h3>{mode === 'structure' ? 'Chưa mở được cấu trúc' : 'Chuẩn bị dữ liệu phân tích'}</h3><p>{mode === 'structure' ? "Kiểm tra kết nối hoặc thu hẹp nhánh. Cấu trúc chỉ dùng thông tin dự án Git, không gọi AI." : "Kiến trúc và Phụ thuộc sử dụng dữ liệu phiên bản đã phân tích. Cây thư mục vẫn hoạt động độc lập."}</p>{mode !== 'structure' && <button type="button" className="primary-button" disabled={preparing} onClick={() => void prepare()}>{preparing ? 'Đang đọc dữ liệu…' : 'Đọc và phân tích dự án'}</button>}{query.scope && <button type="button" onClick={() => setScope('')}>Về dự án</button>}</div>}
    {current && <><div className="sr-diagram-summary"><div><h2>{current.title}</h2><span>{current.nodes.length}/{current.total_nodes} thành phần · {current.edges.length}/{current.total_edges} quan hệ</span></div><span className={`sr-layout-badge${current.layout_engine !== 'archify' ? ' is-fallback' : ''}`}>{current.layout_engine === 'archify' ? "" : 'Bố trí đơn giản'}</span></div>
      {current.truncated && <FormNotice>Phạm vi hiển thị đã giới hạn. Mở một nhóm hoặc focus một file để xem tiếp; số tổng vẫn được giữ.</FormNotice>}
      {current.coverage?.status === 'partial' && <FormNotice>Phân tích chưa đầy đủ: {current.coverage.analyzed_files.length} file đã phân tích, {current.coverage.unsupported_files.length} file ngoài phạm vi và {current.coverage.unparsed_files.length} file chưa parse được. Thiếu cạnh không có nghĩa là không có phụ thuộc.</FormNotice>}
      <div className="sr-diagram-mobile-tabs" role="group" aria-label="Vùng khám phá">{[['canvas', 'Sơ đồ'], ['list', 'Danh sách'], ['details', 'Chi tiết']].map(([id, label]) => <button type="button" key={id} aria-pressed={panel === id} onClick={() => setPanel(id!)}>{label}</button>)}</div>
      <div className={`sr-diagram-grid panel-${panel}`}><aside className="sr-diagram-navigator"><p className="sr-diagram-eyebrow">THƯ MỤC</p><h3>{mode === 'structure' ? 'Cây thư mục' : 'Thành phần'}</h3><p className="sr-subtle">Chọn để xem chi tiết. Mở nhóm để đi sâu.</p><ul>{current.nodes.map(node => <li key={node.id}><button type="button" className={selected === node.path ? 'is-selected' : ''} onClick={() => choose(node.path)} title={node.path}><span aria-hidden="true">{node.kind === 'file' ? '◇' : '▧'}</span><span>{node.label}</span>{node.member_count > 0 && <small>{node.member_count}</small>}</button>{['directory', 'module'].includes(node.kind) && <button type="button" aria-label={`Mở nhánh ${node.path}`} onClick={() => expand(node.path)}>↳</button>}</li>)}</ul></aside>
        <section className="sr-diagram-stage" aria-label={current.title}><div className="sr-diagram-canvas" onKeyDown={event => { if (event.key === 'Escape') { setStep(null); setPlaying(false); setExpandedCanvas(false) } }}><DiagramCanvas key={`${currentScope}:${refresh}`} value={current} selected={selected} expanded={query.expanded ?? []} activeStep={step} camera={camera} onChoose={choose} onExpand={expand} onInit={instance => { flow.current = instance; if (!camera) requestAnimationFrame(() => { void instance.fitView({ padding: .18, maxZoom: 1.1 }) }) }} onMove={setCamera} /></div><div className="sr-diagram-legend">{mode === 'structure' ? <span>Đường nối biểu thị quan hệ chứa</span> : <><span>→ Bên sử dụng đến bên được sử dụng</span><span>×N: số quan hệ được tổng hợp</span></>}<span>Chọn node/cạnh để xem bằng chứng</span></div>
          {mode !== 'structure' && <section className="sr-walkthrough" aria-label="Khám phá flow"><div><h3>Khám phá luồng quan hệ</h3><span className="sr-subtle">Luồng tĩnh có bằng chứng · chưa phải runtime trace</span></div>{current.steps.length ? step === null ? <button type="button" onClick={() => setStep(0)}>Khám phá từng bước →</button> : <><div className="sr-walkthrough-step" aria-live="polite"><span>{step + 1}/{current.steps.length}</span><strong>{current.steps[step]?.title}</strong><p>{current.steps[step]?.description}</p></div><div className="sr-step-controls"><button type="button" disabled={step === 0} onClick={() => setStep(Math.max(0, step - 1))}>Trước</button><button type="button" disabled={reduced} title={reduced ? 'Chế độ giảm chuyển động: dùng nút Tiếp' : undefined} onClick={() => setPlaying(v => !v)}>{playing ? 'Tạm dừng' : 'Phát'}</button><button type="button" disabled={step + 1 >= current.steps.length} onClick={() => setStep(Math.min(current.steps.length - 1, step + 1))}>Tiếp</button><button type="button" onClick={() => { const edge = current.edges.find(e => e.id === current.steps[step]?.edge_ids[0]); if (edge?.evidence[0]) choose(edge.evidence[0].path, edge.id) }}>Xem bằng chứng</button><button type="button" onClick={() => { setStep(null); setPlaying(false); void flow.current?.fitView({ padding: .2, duration: duration() }) }}>Thoát flow</button></div></> : <p>Chưa có quan hệ đủ bằng chứng trong scope này. Mở nhóm hoặc thay loại quan hệ để khám phá.</p>}</section>}
        </section><Inspector key={`${currentScope}:${selected}:${selectedEdge}`} project={project} commit={commit} path={selected} proof={proof} document={current} onChoose={choose} prepare={() => void prepare()} /></div>
      <details className="sr-diagram-limitations"><summary>Phạm vi và giới hạn của sơ đồ</summary><ul>{current.limitations.map(text => <li key={text}>{text}</li>)}</ul>{current.coverage && <CoverageDetails coverage={current.coverage} />}</details>
      {mode !== 'structure' && <Assistance key={`${project}:${commit}`} base={`/projects/${project}/snapshots/${commit}`} path={selected} choose={(path) => choose(path)} />}
      <div className="sr-diagram-print"><h2>{current.title}</h2><p>{current.repository_url} · {commit}</p><img src={printSvg} alt={current.title} /><p>{current.limitations.join(' ')}</p></div>
    </>}
    {notice && <p role="status" className="sr-diagram-save-status">{notice}</p>}
  </div>
}

function CommitPicker({ commit, overview, onOpen }: { commit: string; overview: Overview | null; onOpen: (sha: string) => void }) {
  const [sha, setSha] = useState(commit)
  return <form onSubmit={event => { event.preventDefault(); onOpen(sha) }}><label htmlFor="diagram-commit">Phiên bản mã nguồn</label><div><input id="diagram-commit" list="diagram-commits" value={sha} onChange={e => setSha(e.target.value)} required pattern="[0-9a-f]{40}" maxLength={40} placeholder="Chọn commit hoặc dán SHA đầy đủ" /><datalist id="diagram-commits">{overview?.commits?.map(item => <option value={item.sha} key={item.sha}>{item.message}</option>)}</datalist><button type="submit">Mở phiên bản</button></div></form>
}

export function LegacyDiagramWorkspace({ embedded = false }: { embedded?: boolean }) {
  const { projectId = '' } = useParams()
  const [params, setParams] = useSearchParams()
  const commit = params.get('commit') ?? ''
  const mode: Mode = modes.some(m => m.id === params.get('mode')) ? params.get('mode') as Mode : 'structure'
  const [overview, setOverview] = useState<Overview | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    productRequest<Overview>(`/projects/${projectId}/repository`).then(value => {
      if (!active) return
      setOverview(value)
      if (!commit && value.commits[0]) { setParams(previous => { const next = new URLSearchParams(previous); next.set('commit', value.commits[0]!.sha); return next }, { replace: true }) }
    }).catch(cause => { if (active) setError(message(cause)) })
    return () => { active = false }
    // Keep the pinned URL commit; branch updates never silently change an open snapshot.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectId])
  return <section className="sr-diagram-workspace" aria-label="Không gian sơ đồ dự án">{!embedded && <><Link className="back-link" to={`/app/projects/${projectId}`}>← Về dự án</Link><p className="sr-diagram-eyebrow">REPOSITORY THƯ MỤC</p><h1>Hiểu dự án qua từng góc nhìn</h1><p className="sr-subtle">Khám phá cấu trúc, kiến trúc và quan hệ phụ thuộc trên cùng một phiên bản mã nguồn.</p></>}
    <div className="sr-repository-heading"><div><strong>{overview?.full_name ?? 'Repository đã chọn'}</strong><span>{overview?.default_branch ?? 'Commit cố định'} · {commit ? commit.slice(0, 12) : 'Đang xác định phiên bản'}</span></div><CommitPicker key={commit} commit={commit} overview={overview} onOpen={sha => setParams(previous => { const next = new URLSearchParams(previous); next.set('commit', sha); next.delete('path'); next.delete('scope'); return next })} /></div>
    {error && <FormNotice error>{error} Vẫn có thể mở commit đã lưu bằng SHA đầy đủ.</FormNotice>}
    <div className="sr-diagram-modes" role="group" aria-label="Chế độ sơ đồ">{modes.map(item => <button type="button" key={item.id} aria-pressed={mode === item.id} onClick={() => setParams(previous => { const next = new URLSearchParams(previous); next.set('mode', item.id); next.delete('scope'); return next })}><span>{item.title}</span><small>{item.description}</small></button>)}</div>
    {/^[a-f0-9]{40}$/.test(commit) ? <DiagramModeView key={`${projectId}:${commit}:${mode}`} project={projectId} commit={commit} mode={mode} /> : <p role="status">Chọn một commit để mở sơ đồ dự án.</p>}
  </section>
}
