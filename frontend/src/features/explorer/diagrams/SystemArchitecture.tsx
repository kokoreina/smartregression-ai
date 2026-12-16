import { progressLabel } from '../../../content/presentation'
import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { useSearchParams } from 'react-router-dom'
import type { components } from '../../../types/generated'
import { AccountError, productRequest } from '../../auth/authClient'
import { useRepositorySync } from '../../projects/repositorySyncContext'
import { ArchitectureToolbar, type ArchitectureVersionInfo } from './ArchitectureToolbar'
import { EvidenceInspector } from './EvidenceInspector'
import './systemArchitecture.css'

type View = components['schemas']['SystemArchitectureView']
type Document = components['schemas']['SystemDocument']
type Render = components['schemas']['SystemRender']
type Job = components['schemas']['SystemJob']
type Source = components['schemas']['SourceRange']
type ComponentItem = Document['components'][number]

const CACHE_NAME_RE = /(?:^|[-_.])(redis|valkey|memcached|elasticache|dragonfly|keydb|cache)(?:$|[-_.])/i
const DB_NAME_RE = /(?:^|[-_.])(mongo(?:db)?|postgres(?:ql)?|mysql|mariadb|elastic(?:search)?|opensearch|cassandra|dynamodb|sqlite|cockroach|clickhouse|neo4j|influx|db|database)(?:$|[-_.])/i
const MQ_NAME_RE = /(?:^|[-_.])(rabbit(?:mq)?|kafka|redpanda|nats|activemq|pulsar|sqs|sns|queue|broker|eventbus|pubsub)(?:$|[-_.])/i
const GATEWAY_NAME_RE = /(?:^|[-_.])(nginx|alb|nlb|elb|haproxy|envoy|traefik|kong|caddy|gateway|ingress|proxy|balancer)(?:$|[-_.])/i

function isCacheComponent(comp: ComponentItem): boolean {
  const tech = comp.technology.toLowerCase()
  return tech.includes('cache') || tech.includes('redis') || tech.includes('memcached') || tech.includes('valkey') || CACHE_NAME_RE.test(comp.label)
}

function isDatabaseComponent(comp: ComponentItem): boolean {
  if (isCacheComponent(comp)) return false
  return comp.category === 'database' || (comp.technology === 'Docker service' && DB_NAME_RE.test(comp.label))
}

function isMessagingComponent(comp: ComponentItem): boolean {
  return comp.category === 'messaging' || (comp.technology === 'Docker service' && MQ_NAME_RE.test(comp.label))
}

function isGatewayComponent(comp: ComponentItem): boolean {
  const tech = comp.technology.toLowerCase()
  return comp.category === 'infrastructure' || tech.includes('nginx') || tech.includes('alb') || tech.includes('gateway') || tech.includes('haproxy') || tech.includes('envoy') || tech.includes('traefik') || tech.includes('kong') || GATEWAY_NAME_RE.test(comp.label)
}

function componentRoleBadge(comp: ComponentItem): string {
  if (isCacheComponent(comp)) return 'Cache'
  if (isDatabaseComponent(comp)) return 'Database'
  if (isMessagingComponent(comp)) return 'Hàng đợi và sự kiện'
  if (isGatewayComponent(comp)) return comp.technology !== 'Docker service' ? `Gateway / Edge · ${comp.technology}` : 'Gateway / Edge'
  if (comp.category === 'frontend' || comp.category === 'mobile') return 'Client App'
  if (comp.category === 'worker') return 'Service · Worker'
  if (comp.category === 'external') return 'External Service'
  return 'Service'
}

const running = (job?: Job | null) => !!job && ['queued', 'running'].includes(job.status)
const message = (error: unknown) => error instanceof Error ? error.message : 'Chưa kết nối được. Kết quả đã lưu vẫn được giữ.'

export function SystemArchitecture({ project, archived, legacy }: { project: string; archived: boolean; legacy: ReactNode }) {
  const [params, setParams] = useSearchParams(), sync = useRepositorySync()
  const scope = params.get('architecture_scope') ?? ''
  const historical = params.get('artifact_commit'), latest = sync?.overview?.commits[0]?.sha
  const [value, setValue] = useState<View | null>(null), [fallback, setFallback] = useState(false)
  const [refreshError, setRefreshError] = useState('')
  const [error, setError] = useState(''), [busy, setBusy] = useState(false), [epoch, setEpoch] = useState(0)
  const flight = useRef(false), initial = useRef(false), pollingJob = useRef(false)
  const base = `/projects/${project}/architecture/system`
  const selection = useRef(base+'?'+scope)
  useEffect(()=>{selection.current=base+'?'+scope},[base,scope])
  const analyzerVersion=value?.analyzer_version ?? '2'
  const refresh = useCallback(async () => {
    const next = await productRequest<View>(base + '?' + new URLSearchParams({scope, ...(historical ? {commit:historical} : {})}))
    if (historical && next.document && next.document.commit !== historical) throw new Error('Sơ đồ không khớp phiên bản đã chọn.')
    return next
  }, [base, historical, scope])
  useEffect(() => {
    let active = true, fetching = false
    async function poll() {
      if (fetching || document.hidden) return
      fetching = true
      try { const next = await refresh(); if (active) { setValue(next); pollingJob.current = running(next.job); setRefreshError('') } }
      catch (cause) {
        if (active && cause instanceof AccountError && (cause.status === 404 || cause.code === 'architecture_unavailable')) setFallback(true)
        else if (active) setRefreshError(message(cause))
      } finally { fetching = false }
    }
    void poll()
    let ticks = 0
    const timer = window.setInterval(() => { if (pollingJob.current || ++ticks % 10 === 0) void poll() }, 3000)
    const focus = () => void poll()
    window.addEventListener('focus', focus); window.addEventListener('system-architecture-refresh', focus)
    return () => { active = false; clearInterval(timer); window.removeEventListener('focus', focus); window.removeEventListener('system-architecture-refresh', focus) }
  }, [refresh, latest, epoch])
  const prepare = useCallback(async (commit: string) => {
    if (flight.current || archived) return
    flight.current = true; setBusy(true); setError('')
    const chosen=base+'?'+scope
    try {
      const scopeDigest = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(scope+'|'+analyzerVersion)))).map(n=>n.toString(16).padStart(2,'0')).join('').slice(0,32)
      const job = await productRequest<Job>(base + '/jobs', 'POST', { commit, scope, operation: scope ? 'subsystem' : 'overview', idempotency_key: `system-v2-${commit}-${scopeDigest}` })
      if(selection.current===chosen){setValue(old => old ? { ...old, job } : old); setEpoch(old => old+1)}
    } catch (cause) { setError(message(cause)) } finally { flight.current = false; setBusy(false) }
  }, [base, archived, scope, analyzerVersion])
  useEffect(() => {
    if (!fallback && value && !historical && !value.document && !value.job && value.current_commit && !initial.current && !archived) {
      const commit = value.current_commit
      const timer = window.setTimeout(() => { initial.current = true; void prepare(commit) }, 0)
      return () => { clearTimeout(timer) }
    }
  }, [value, historical, archived, fallback, prepare])
  async function resume() {
    if (!value?.job || flight.current) return
    flight.current = true; setBusy(true); setError('')
    try { await productRequest(base+`/jobs/${value.job.id}/resume`, 'POST', {}); setEpoch(old => old+1) }
    catch (cause) { setError(message(cause)) } finally { flight.current = false; setBusy(false) }
  }
  function chooseScope(path: string) {
    initial.current=false; setValue(null); setError('')
    setParams(old=>{const next=new URLSearchParams(old);if(path)next.set('architecture_scope',path);else next.delete('architecture_scope');next.delete('architecture_view');next.delete('architecture_group');next.delete('architecture_service');next.delete('architecture_flow');return next})
  }
  if (fallback) return <>{legacy}</>
  const doc = value?.document, active = running(value?.job)
  const originBadge = doc ? (doc.origin === 'static' ? 'Bản tĩnh từ mã nguồn' : doc.ai_complete === false ? 'AI đã lưu một phần · nét đứt = suy luận' : 'Có giải thích AI · nét đứt = suy luận') : null
  const branchName = value?.default_branch || sync?.overview?.default_branch || 'Chưa xác định'
  const knownCommits = sync?.overview?.commits ?? []
  const commitIndex = doc ? knownCommits.findIndex(item => item.sha === doc.commit) : -1
  const matchedCommit = commitIndex >= 0 ? knownCommits[commitIndex] : undefined
  const isLatestCommit = Boolean(doc && latest && doc.commit === latest)
  const formatStamp = (iso?: string | null) => {
    if (!iso) return ''
    const parsed = new Date(iso)
    if (Number.isNaN(parsed.getTime())) return ''
    return parsed.toLocaleString('vi-VN', {
      hour: '2-digit',
      minute: '2-digit',
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
    })
  }
  const commitTimeText = formatStamp(matchedCommit?.date)
  const createdTimeText = formatStamp(doc?.created_at)
  const versionSummaryStatus = !doc
    ? ''
    : isLatestCommit
      ? `Phiên bản mới nhất trên nhánh ${branchName}`
      : commitIndex > 0
        ? `Commit gần thứ #${commitIndex + 1} trên nhánh ${branchName} (cũ hơn bản mới nhất ${latest?.slice(0, 7) ?? ''})`
        : latest && doc.commit !== latest
          ? `Phiên bản cũ hơn HEAD (${latest.slice(0, 7)}) trên nhánh ${branchName}`
          : `Thuộc nhánh ${branchName}`
  const versionInfo: ArchitectureVersionInfo | undefined = doc
    ? {
        originBadge,
        isAiOrigin: doc.origin !== 'static',
        branchName,
        commitSha: doc.commit,
        commitMessage: matchedCommit?.message,
        statusText: versionSummaryStatus,
        commitTimeText: commitTimeText || undefined,
        createdTimeText: createdTimeText || undefined,
      }
    : undefined
  const isNotMicroservice = value?.job?.error_code === 'not_microservice'
  return <div className="system-architecture">
    {(error || refreshError) && <p className="system-notice is-error" role="alert">{error || refreshError}</p>}
    {isNotMicroservice ? (
      <section className="system-notice is-error" role="alert" aria-label="Thông báo loại kiến trúc">
        <strong>Dự án này không phải là dự án microservice, vui lòng chọn một dự án khác.</strong>
      </section>
    ) : <>
      {historical && <p className="system-notice">Đang xem phiên bản đã lưu. <button onClick={() => setParams(old => { const next=new URLSearchParams(old);next.delete('artifact_commit');return next })}>Về tổng quan hiện tại</button></p>}
      {value?.update_available && !historical && <p className="system-notice">Có bản cập nhật cho sơ đồ. Sơ đồ đang xem vẫn giữ nguyên.<button disabled={busy || active || archived} onClick={() => void prepare((value.current_commit ?? value.document?.commit)!)}>Đọc và cập nhật kiến trúc</button></p>}
      {value?.job && (active || ['failed','interrupted'].includes(value.job.status)) && <section className="system-progress" aria-label="Tiến độ kiến trúc"><strong>{progressLabel(value.job.status, value.job.phase)}</strong><p>{value.job.processed}/{value.job.total} {value.job.phase.includes('AI') ? 'gói' : 'file'}</p>{active && <progress value={value.job.total ? value.job.processed : undefined} max={value.job.total || 1} />}
        {!active && <><p>Dữ liệu đã xử lý và sơ đồ trước đó vẫn còn.</p><button disabled={busy || archived} onClick={() => void resume()}>Tiếp tục từ dữ liệu đã lưu</button><details><summary>Chi tiết lỗi</summary><code>{value.job.error_code}</code></details></>}</section>}
      {!doc && !active && <p role="status">{archived ? 'Chưa có kiến trúc đã lưu cho dự án này.' : 'Đang xác định phiên bản và đọc dự án…'}</p>}
      {scope && <p className="system-notice">Đang xem sâu: <code>{scope}</code> <button onClick={()=>chooseScope('')}>Về tổng quan dự án</button></p>}
      {doc && (doc.readiness==='inventory' ? <p role="status">Bản đồ đã sẵn sàng; đang đọc mã và cấu hình để dựng sơ đồ có bằng chứng.</p> : <NativeSystemDiagram key={`${doc.commit}:${doc.revision}:${doc.scope}:${doc.context_hash}:${doc.origin}`} doc={doc} project={project} versionInfo={versionInfo!} updateTrigger={value?.update_available && !historical ? { disabled: busy || active || archived, onUpdate: () => void prepare((value.current_commit ?? value.document?.commit)!) } : undefined} />)}
    </>}
  </div>
}

type StageDisplayMode = 'projector' | 'dark-hc'
type StageRegion = 'all' | 'upper' | 'data' | ''
interface StageSpotlight {
  id: string
  label: string
  inCount: number
  outCount: number
}

function resolveAppStageMode(): StageDisplayMode {
  if (typeof document === 'undefined') return 'dark-hc'
  const theme =
    document.documentElement.dataset.theme ??
    (typeof window !== 'undefined' && window.matchMedia('(prefers-color-scheme: dark)').matches
      ? 'dark'
      : 'light')
  return theme === 'light' ? 'projector' : 'dark-hc'
}

function NativeSystemDiagram({ doc, project, versionInfo, updateTrigger }: { doc: Document; project: string; versionInfo: ArchitectureVersionInfo; updateTrigger?: { disabled: boolean; onUpdate: () => void } }) {
  const [params,setParams] = useSearchParams(), [loaded,setLoaded] = useState<{key:string;value:Render} | null>(null), [error,setError] = useState('')
  const [retry,setRetry] = useState(0), [selected,setSelected] = useState(''), [source,setSource] = useState<Source | null>(null), [activeProofId,setActiveProofId] = useState(''), [expanded,setExpanded] = useState(false)
  const [renderedIds, setRenderedIds] = useState<{ key: string; ids: string[] } | null>(null)
  const [stageMode, setStageMode] = useState<StageDisplayMode>(resolveAppStageMode)
  const [compactLabels, setCompactLabels] = useState(false)
  const [flowAnimated, setFlowAnimated] = useState(false)
  const [stageLiveMotion, setStageLiveMotion] = useState(true)
  const [activeRegion, setActiveRegion] = useState<StageRegion>('all')
  const [zoomPercent, setZoomPercent] = useState(100)
  const [stageLegendOpen, setStageLegendOpen] = useState(false)
  const [spotlight, setSpotlight] = useState<StageSpotlight | null>(null)
  const [stageEvidenceOpen, setStageEvidenceOpen] = useState(false)
  const sourceFlight = useRef(0)
  const iframe = useRef<HTMLIFrameElement>(null), dialog = useRef<HTMLDialogElement>(null)
  const iframeReady = useRef(false)
  const pendingCamera = useRef<Array<{ action: 'region'; region: 'all' | 'upper' | 'data' } | { action: 'zoom'; factor: number } | { action: 'reset' }>>([])
  const filteredViews = doc.views.filter(v => v.id !== 'ci' && v.id !== 'local')
  const views = filteredViews.length ? filteredViews : doc.views
  const view = views.find(v=>v.id === params.get('architecture_view')) ?? views.find(v=>v.component_ids.length) ?? views[0]
  const viewComponents = doc.components.filter(c => view?.component_ids.includes(c.id))
  const focusedServiceId = viewComponents.some(c => c.id === params.get('architecture_service')) ? params.get('architecture_service') : null
  const node = doc.components.find(c=>c.id === selected), edge = doc.relationships.find(e=>e.id === selected)
  const proofs = (node?.evidence_ids ?? edge?.evidence_ids ?? []).map(id=>doc.evidence.find(e=>e.id===id)!).filter(Boolean)
  const base = `/projects/${project}/architecture/system`
  const renderQuery = `commit=${doc.commit}&scope=${encodeURIComponent(doc.scope ?? '')}${doc.revision ? `&revision=${doc.revision}` : ''}&view=${view?.id ?? 'overview'}`
  const renderKey = `${base}:${doc.commit}:${doc.scope}:${doc.revision}:${doc.context_hash}:${doc.origin}:${view?.id}`
  const activeRenderedIdSet =
    renderedIds?.key === renderKey && renderedIds.ids.length > 0
      ? new Set(renderedIds.ids)
      : null
  const filterVisiblePeerEdges = (rels: Document['relationships'], peerKey: 'source' | 'target') => {
    const compById = new Map(doc.components.map(c => [c.id, c]))
    const scoped = rels.filter(e => {
      if (view && !view.relationship_ids.includes(e.id)) return false
      const peerId = e[peerKey]
      if (activeRenderedIdSet) return activeRenderedIdSet.has(peerId)
      const peer = compById.get(peerId)
      return !peer || (peer.technology !== 'Logical module' && peer.technology !== 'Logical service')
    })
    const bestByPeer = new Map<string, Document['relationships'][number]>()
    for (const rel of scoped) {
      const peerId = rel[peerKey]
      const prev = bestByPeer.get(peerId)
      if (!prev) {
        bestByPeer.set(peerId, rel)
      } else if (
        (rel.interactions?.length ?? 0) > (prev.interactions?.length ?? 0) ||
        (!!rel.protocol && !prev.protocol)
      ) {
        bestByPeer.set(peerId, rel)
      }
    }
    return Array.from(bestByPeer.values())
  }
  const outgoing = node ? filterVisiblePeerEdges(doc.relationships.filter(e => e.source === node.id), 'target') : []
  const incoming = node ? filterVisiblePeerEdges(doc.relationships.filter(e => e.target === node.id), 'source') : []
  const render = loaded?.key === renderKey ? loaded.value : null
  const frameUrl = render?.html ? `/api/v1${base}/render/frame?${renderQuery}` : ''
  useEffect(()=>{
    let active=true
    productRequest<Render>(`${base}/render?${renderQuery}`).then(value=>{if(active){setLoaded({key:renderKey,value});setError('')}}).catch(cause=>{if(active)setError(message(cause))})
    return ()=>{active=false}
  },[base,renderQuery,renderKey,retry])
  const focusNodesKey = focusedServiceId ?? ''
  const focusAnchorId = focusedServiceId ?? ''
  const postThemeSignal = useCallback((nonce: string, force = false) => {
    const win = iframe.current?.contentWindow
    if (!win) return
    const theme = document.documentElement.dataset.theme ?? (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')
    win.postMessage({ type: 'architecture-theme', nonce, theme, force }, '*')
  }, [])
  const postFocusSignal = useCallback((nonce: string, focusKey: string, anchorId = '') => {
    const win = iframe.current?.contentWindow
    if (!win) return
    const ids = focusKey ? focusKey.split(',') : []
    win.postMessage({ type: 'architecture-focus', nonce, ids, anchorId }, '*')
  }, [])
  const postStageSignals = useCallback((nonce: string, isStage: boolean, mode: StageDisplayMode, compact: boolean, flow: boolean, live: boolean) => {
    const win = iframe.current?.contentWindow
    if (!win) return
    win.postMessage({ type: 'architecture-stage', nonce, stage: isStage }, '*')
    if (isStage) {
      win.postMessage({ type: 'architecture-display-mode', nonce, mode }, '*')
      win.postMessage({ type: 'architecture-live-motion', nonce, enabled: live }, '*')
    }
    win.postMessage({ type: 'architecture-compact-labels', nonce, compact: isStage && compact }, '*')
    win.postMessage({ type: 'architecture-flow-animate', nonce, enabled: isStage && flow }, '*')
  }, [])
  const renderNonce = render?.nonce ?? ''
  const openProjectorStage = useCallback(() => {
    pendingCamera.current = []
    setStageMode(resolveAppStageMode())
    setStageLiveMotion(true)
    setActiveRegion('all')
    setZoomPercent(100)
    setStageLegendOpen(false)
    setStageEvidenceOpen(false)
    setSpotlight(null)
    setExpanded(true)
  }, [])
  const closeProjectorStage = useCallback(() => {
    pendingCamera.current = []
    setExpanded(false)
    setStageLegendOpen(false)
    setStageEvidenceOpen(false)
    setSpotlight(null)
  }, [])
  const postCamera = useCallback((payload: { action: 'region'; region: 'all' | 'upper' | 'data' } | { action: 'zoom'; factor: number } | { action: 'reset' }) => {
    if (!renderNonce || !iframe.current?.contentWindow || !iframeReady.current) {
      pendingCamera.current.push(payload)
      return
    }
    iframe.current.contentWindow.postMessage({ type: 'architecture-camera', nonce: renderNonce, ...payload }, '*')
  }, [renderNonce])
  useEffect(() => {
    iframeReady.current = false
    pendingCamera.current = []
  }, [renderKey, expanded])
  const clearStageSpotlight = useCallback(() => {
    setSpotlight(null)
    setStageEvidenceOpen(false)
    if (renderNonce && iframe.current?.contentWindow) {
      iframe.current.contentWindow.postMessage({ type: 'architecture-clear-spotlight', nonce: renderNonce }, '*')
    }
  }, [renderNonce])
  useEffect(() => {
    if (!renderNonce || expanded) return
    postThemeSignal(renderNonce, false)
    const observer = new MutationObserver(() => postThemeSignal(renderNonce, true))
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] })
    return () => observer.disconnect()
  }, [renderNonce, expanded, postThemeSignal])
  useEffect(() => {
    if (!renderNonce) return
    postStageSignals(renderNonce, expanded, stageMode, compactLabels, flowAnimated, stageLiveMotion)
  }, [renderNonce, expanded, stageMode, compactLabels, flowAnimated, stageLiveMotion, postStageSignals])
  useEffect(() => {
    if (!renderNonce) return
    postFocusSignal(renderNonce, focusNodesKey, focusAnchorId)
  }, [renderNonce, focusNodesKey, focusAnchorId, postFocusSignal])
  useEffect(() => {
    if (!expanded) return
    const onKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null
      if (target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName)) return
      if (event.key === '1') setStageMode('projector')
      else if (event.key === '2') setStageMode('dark-hc')
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [expanded])
  const read = useCallback(async (proof:Document['evidence'][number])=>{
    const request = ++sourceFlight.current
    setActiveProofId(proof.id)
    try{const value=await productRequest<Source>(`${base}/source?commit=${doc.commit}&path=${encodeURIComponent(proof.path)}&start=${proof.line_start ?? 1}&end=${proof.line_end ?? 80}`);if(value.commit!==doc.commit || value.path!==proof.path)throw new Error('Bằng chứng không khớp phiên bản.');if(request===sourceFlight.current)setSource(value)}catch(cause){if(request===sourceFlight.current)setError(message(cause))}
  },[base,doc.commit])
  const openSelection = useCallback((id:string)=>{
    sourceFlight.current++
    setSelected(id)
    setSource(null)
    setActiveProofId('')
    const chosenNode=doc.components.find(c=>c.id===id)
    const chosenEdge=doc.relationships.find(e=>e.id===id)
    const firstId=chosenNode?.evidence_ids[0] ?? chosenEdge?.evidence_ids[0]
    const firstProof=firstId ? doc.evidence.find(e=>e.id===firstId) : undefined
    if(firstProof) void read(firstProof)
  },[doc.components,doc.relationships,doc.evidence,read])
  const focusInDiagram = useCallback((opts:{nodeId?:string;edgeId?:string;fromId?:string;toId?:string})=>{
    if(!render || !iframe.current?.contentWindow)return
    iframe.current.contentWindow.postMessage({type:'architecture-select',nonce:render.nonce,...opts},'*')
  },[render])
  useEffect(()=>{
    function receive(event:MessageEvent){
      if(event.source!==iframe.current?.contentWindow || event.origin!=='null' || !render || event.data?.nonce!==render.nonce)return
      if(event.data.type==='architecture-ready' && Array.isArray(event.data.nodeIds)){
        iframeReady.current = true
        setRenderedIds({ key: renderKey, ids: event.data.nodeIds.filter((x: unknown): x is string => typeof x === 'string') })
        if (expanded) {
          postStageSignals(render.nonce, true, stageMode, compactLabels, flowAnimated, stageLiveMotion)
        } else {
          postThemeSignal(render.nonce, true)
          postStageSignals(render.nonce, false, stageMode, false, false, true)
        }
        postFocusSignal(render.nonce, focusNodesKey, focusAnchorId)
        const queued = pendingCamera.current.splice(0)
        if (queued.length && iframe.current?.contentWindow) {
          for (const item of queued) {
            iframe.current.contentWindow.postMessage({ type: 'architecture-camera', nonce: render.nonce, ...item }, '*')
          }
        }
        return
      }
      if(event.data.type==='architecture-zoom' && typeof event.data.percent==='number'){
        setZoomPercent(event.data.percent)
        if (typeof event.data.region==='string' && ['all','upper','data',''].includes(event.data.region)) {
          setActiveRegion(event.data.region as StageRegion)
        }
        return
      }
      if(event.data.type==='architecture-mode-shortcut' && ['projector','dark-hc'].includes(event.data.mode)){
        setStageMode(event.data.mode as StageDisplayMode)
        return
      }
      if(event.data.type==='architecture-spotlight'){
        if (typeof event.data.id==='string' && event.data.id) {
          setSpotlight({
            id: event.data.id,
            label: typeof event.data.label==='string' ? event.data.label : event.data.id,
            inCount: typeof event.data.inCount==='number' ? event.data.inCount : 0,
            outCount: typeof event.data.outCount==='number' ? event.data.outCount : 0,
          })
        } else {
          setSpotlight(null)
          setStageEvidenceOpen(false)
        }
        return
      }
      if(event.data.type==='architecture-close'){closeProjectorStage();return}
      if(event.data.type==='architecture-open-github' && typeof event.data.path==='string'){
        const rawPath = event.data.path.trim().replace(/^\/+/, '')
        const lineNum = typeof event.data.line === 'number' && Number.isFinite(event.data.line) && event.data.line >= 1
          ? Math.floor(event.data.line)
          : 1
        const repoBase = (doc.repository_url ?? '').replace(/\/+$/, '')
        if (
          repoBase.startsWith('https://github.com/') &&
          rawPath &&
          !rawPath.includes('..') &&
          !rawPath.includes('://') &&
          doc.commit
        ) {
          const encoded = rawPath.split('/').map(encodeURIComponent).join('/')
          const targetUrl = `${repoBase}/blob/${encodeURIComponent(doc.commit)}/${encoded}#L${lineNum}`
          window.open(targetUrl, '_blank', 'noopener,noreferrer')
        }
        return
      }
      if(event.data.type==='architecture-fullscreen'){
        if (expanded) closeProjectorStage()
        else openProjectorStage()
        return
      }
      if(event.data.type==='architecture-node' && typeof event.data.id==='string' && doc.components.some(c=>c.id===event.data.id)){openSelection(event.data.id);return}
      if(event.data.type==='architecture-edge'){
        const id=typeof event.data.id==='string' ? event.data.id : ''
        const from=typeof event.data.from==='string' ? event.data.from : ''
        const to=typeof event.data.to==='string' ? event.data.to : ''
        const matched=doc.relationships.find(e=>id && e.id===id) ?? doc.relationships.find(e=>from && to && e.source===from && e.target===to)
        if(matched) openSelection(matched.id)
      }
    }
    window.addEventListener('message',receive);return()=>window.removeEventListener('message',receive)
  },[render,renderKey,doc.repository_url,doc.commit,doc.components,doc.relationships,openSelection,expanded,stageMode,compactLabels,flowAnimated,stageLiveMotion,postStageSignals,postThemeSignal,postFocusSignal,focusNodesKey,focusAnchorId,openProjectorStage,closeProjectorStage])
  useEffect(()=>{ if(expanded) dialog.current?.showModal();else if(dialog.current?.open){dialog.current.close()} },[expanded])
  function select(key:string,value:string){
    sourceFlight.current++;setSource(null);setActiveProofId('')
    if (key === 'architecture_service' && value) {
      openSelection(value)
    } else {
      setSelected('')
    }
    setParams(old=>{
      const next=new URLSearchParams(old)
      if(value)next.set(key,value);else next.delete(key)
      if(key==='architecture_view'){next.delete('architecture_group');next.delete('architecture_service');next.delete('architecture_flow')}
      if(key==='architecture_service' && value){next.delete('architecture_flow')}
      if(key==='architecture_flow' && value){next.delete('architecture_service')}
      return next
    })
  }
  const frame=frameUrl ? <iframe key={`${renderKey}:${expanded ? 'stage' : 'inline'}`} ref={iframe} title="Sơ đồ kiến trúc Archify" src={frameUrl} sandbox="allow-scripts allow-downloads allow-modals" allow="fullscreen" allowFullScreen onLoad={() => { if (renderNonce) { if (expanded) { postStageSignals(renderNonce, true, stageMode, compactLabels, flowAnimated, stageLiveMotion) } else { postThemeSignal(renderNonce, false); postStageSignals(renderNonce, false, stageMode, false, false, true) } postFocusSignal(renderNonce, focusNodesKey, focusAnchorId) } }} /> : <p role="status">{render?.components===0 ? 'Chưa có thành phần đủ bằng chứng trong góc nhìn này.' : 'Đang bố trí sơ đồ kiến trúc…'}</p>
  const defaultViewId = (views.find(v => v.component_ids.length) ?? views[0])?.id ?? 'overview'
  const categoryOrder: Record<string, number> = {
    frontend: 0,
    mobile: 0,
    infrastructure: 1,
    backend: 2,
    worker: 3,
    messaging: 4,
    database: 5,
    external: 6,
  }
  const viewLinkedIdSet = (() => {
    if (!view || view.id !== 'overview') return null
    const viewRels = doc.relationships.filter(e => view.relationship_ids.includes(e.id))
    if (viewRels.length < 2) return null
    return new Set(viewRels.flatMap(e => [e.source, e.target]))
  })()
  const serviceOptions = [...viewComponents]
    .filter(c => {
      if (c.technology === 'Logical module' || c.technology === 'Logical service') return false
      if (activeRenderedIdSet) return activeRenderedIdSet.has(c.id)
      if (viewLinkedIdSet && !viewLinkedIdSet.has(c.id)) return false
      return true
    })
    .sort((a, b) => (categoryOrder[a.category] ?? 9) - (categoryOrder[b.category] ?? 9) || a.label.localeCompare(b.label))
  function resetFilters() {
    sourceFlight.current++
    setSource(null)
    setActiveProofId('')
    setSelected('')
    if (renderNonce) postFocusSignal(renderNonce, '', '')
    setParams(old => {
      const next = new URLSearchParams(old)
      next.delete('architecture_view')
      next.delete('architecture_group')
      next.delete('architecture_service')
      next.delete('architecture_flow')
      return next
    })
  }
  return <section className="system-diagram" aria-label="Kiến trúc hệ thống có bằng chứng">
    <ArchitectureToolbar
      views={views.map((v, idx) => ({
        id: v.id,
        label: v.label,
        description: v.description,
        badge: idx === 0 ? 'Mặc định' : undefined,
      }))}
      activeViewId={view?.id ?? defaultViewId}
      defaultViewId={defaultViewId}
      groups={serviceOptions.map(c => ({
        id: c.id,
        label: c.label,
        shortLabel: c.label,
        description: `${componentRoleBadge(c)} · ${c.technology}`,
      }))}
      activeGroupId={focusedServiceId ?? ''}
      versionInfo={versionInfo}
      viewDescription={view?.description ?? ''}
      updateTrigger={updateTrigger}
      onSelectView={id => select('architecture_view', id)}
      onSelectGroup={id => select('architecture_service', id)}
      onResetAll={resetFilters}
    />
    {error && <p role="alert" className="system-notice is-error">{error}<button onClick={()=>setRetry(n=>n+1)}>Thử hiển thị lại</button></p>}
    {render?.truncated && <p className="system-notice">Đang hiển thị tối đa 150 thành phần. Chọn service để xem phần còn lại.</p>}
    <div className={`system-layout${selected ? ' has-inspector':''}`}><div className="system-native">{!expanded && frame}</div>
    {selected && (
      <EvidenceInspector
        doc={doc}
        node={node}
        edge={edge}
        proofs={proofs}
        activeProofId={activeProofId}
        source={source}
        outgoing={outgoing}
        incoming={incoming}
        onSelectProof={proof => void read(proof)}
        onSelectTarget={(id, focusOpts) => {
          openSelection(id)
          focusInDiagram(focusOpts)
        }}
        onClose={() => {
          sourceFlight.current++
          setSelected('')
          setSource(null)
          setActiveProofId('')
          if (focusedServiceId) {
            setParams(old => {
              const next = new URLSearchParams(old)
              next.delete('architecture_service')
              return next
            })
          }
          if (renderNonce) postFocusSignal(renderNonce, '', '')
        }}
      />
    )}</div>
    <dialog
      ref={dialog}
      className={`system-fullscreen is-stage is-mode-${stageMode}`}
      onCancel={event => {
        event.preventDefault()
        if (stageLegendOpen) { setStageLegendOpen(false); return }
        if (stageEvidenceOpen) { setStageEvidenceOpen(false); return }
        if (spotlight) { clearStageSpotlight(); return }
        closeProjectorStage()
      }}
    >
      {expanded && (
        <div className="sr-stage-shell">
          {/* Top-Left Floating Pill Bar */}
          <div className="sr-stage-bar is-left" role="toolbar" aria-label="Điều khiển chế độ hiển thị máy chiếu">
            <button type="button" className="sr-stage-pill sr-stage-btn" onClick={closeProjectorStage}>
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <path d="M4 14h6v6" /><path d="M20 10h-6V4" /><path d="m14 10 7-7" /><path d="m3 21 7-7" />
              </svg>
              <span>Thu gọn</span>
              <kbd className="sr-stage-kbd">Esc</kbd>
            </button>

            <div className="sr-stage-pill sr-stage-seg" role="group" aria-label="Chế độ màu sắc sơ đồ">
              <button type="button" className={`sr-stage-btn${stageMode === 'projector' ? ' is-active' : ''}`} aria-pressed={stageMode === 'projector'} onClick={() => setStageMode('projector')}>
                <span aria-hidden="true">☀</span><span>Sáng</span>
              </button>
              <button type="button" className={`sr-stage-btn${stageMode === 'dark-hc' ? ' is-active' : ''}`} aria-pressed={stageMode === 'dark-hc'} onClick={() => setStageMode('dark-hc')}>
                <span aria-hidden="true">◐</span><span>Dark</span>
              </button>
            </div>

            <button
              type="button"
              className={`sr-stage-pill sr-stage-btn${stageLiveMotion ? ' is-active' : ''}`}
              aria-pressed={stageLiveMotion}
              title="Bật hoặc tạm dừng hiệu ứng luồng chạy (Live / Still)"
              onClick={() => setStageLiveMotion(v => !v)}
            >
              <span className={`sr-stage-dot${stageLiveMotion ? ' is-on' : ''}`} aria-hidden="true" />
              <span>{stageLiveMotion ? 'Live' : 'Still'}</span>
            </button>

            <button
              type="button"
              className={`sr-stage-pill sr-stage-btn${compactLabels ? ' is-active' : ''}`}
              aria-pressed={compactLabels}
              title="Ẩn chữ phụ và nhãn cạnh để phóng to tên dịch vụ tối đa"
              onClick={() => setCompactLabels(v => !v)}
            >
              <span className={`sr-stage-dot${compactLabels ? ' is-on' : ''}`} aria-hidden="true" />
              <span>Gọn nhãn</span>
            </button>
          </div>

          {/* Top-Right Floating Pill Bar */}
          <div className="sr-stage-bar is-right" role="toolbar" aria-label="Điều khiển góc nhìn và phóng to sơ đồ">
            <div className="sr-stage-pill sr-stage-seg sr-stage-regions" role="group" aria-label="Chọn vùng hiển thị nhanh">
              <button type="button" className={`sr-stage-btn${activeRegion === 'all' ? ' is-active' : ''}`} onClick={() => { setActiveRegion('all'); postCamera({ action: 'region', region: 'all' }) }}>
                Toàn cảnh
              </button>
              <button type="button" className={`sr-stage-btn${activeRegion === 'upper' ? ' is-active' : ''}`} onClick={() => { setActiveRegion('upper'); postCamera({ action: 'region', region: 'upper' }) }}>
                Gateway &amp; Service
              </button>
              <button type="button" className={`sr-stage-btn${activeRegion === 'data' ? ' is-active' : ''}`} onClick={() => { setActiveRegion('data'); postCamera({ action: 'region', region: 'data' }) }}>
                Tầng Data
              </button>
            </div>

            <button
              type="button"
              className={`sr-stage-pill sr-stage-btn${flowAnimated ? ' is-active' : ''}`}
              aria-pressed={flowAnimated}
              onClick={() => setFlowAnimated(v => !v)}
            >
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <circle cx="6" cy="19" r="3" /><path d="M9 19h8.5a3.5 3.5 0 0 0 0-7h-11a3.5 3.5 0 0 1 0-7H15" /><circle cx="18" cy="5" r="3" />
              </svg>
              <span>Đường đi</span>
            </button>

            <div className="sr-stage-pill sr-stage-seg" role="group" aria-label="Thu phóng sơ đồ">
              <button type="button" className="sr-stage-btn sr-stage-icon" aria-label="Thu nhỏ" title="Thu nhỏ" onClick={() => postCamera({ action: 'zoom', factor: 1.18 })}>−</button>
              <span className="sr-stage-zoom">{zoomPercent}%</span>
              <button type="button" className="sr-stage-btn sr-stage-icon" aria-label="Phóng to" title="Phóng to" onClick={() => postCamera({ action: 'zoom', factor: 0.84 })}>+</button>
              <span className="sr-stage-vsep" aria-hidden="true" />
              <button type="button" className="sr-stage-btn" title="Căn giữa sơ đồ" onClick={() => { setActiveRegion('all'); postCamera({ action: 'reset' }) }}>Căn giữa</button>
            </div>

            <div className="sr-stage-legend-wrap">
              <button
                type="button"
                className={`sr-stage-pill sr-stage-btn sr-stage-help${stageLegendOpen ? ' is-active' : ''}`}
                aria-label="Chú giải màu sắc và phím tắt"
                aria-expanded={stageLegendOpen}
                onClick={() => setStageLegendOpen(v => !v)}
              >
                ?
              </button>
              {stageLegendOpen && (
                <div className="sr-stage-pill sr-stage-popover" role="region" aria-label="Chú giải tầng kiến trúc">
                  <div className="sr-stage-pop-title">Chú giải tầng kiến trúc</div>
                  <ul className="sr-stage-legend-list">
                    <li><span className="sr-swatch is-client" />Client App</li>
                    <li><span className="sr-swatch is-gw" />Gateway / Edge</li>
                    <li><span className="sr-swatch is-svc" />Core Service</li>
                    <li><span className="sr-swatch is-db" />Database</li>
                    <li><span className="sr-swatch is-mq" />Hàng đợi / Sự kiện</li>
                    <li><span className="sr-swatch is-ext" />External Service</li>
                  </ul>
                  <div className="sr-stage-pop-hints">
                    <div>• Di chuột hoặc bấm vào 1 khối để <strong>chỉ hiện khối &amp; luồng liên quan</strong>.</div>
                    <div>• Bấm <strong>Đường đi</strong> để chỉ hiện các luồng kết nối.</div>
                    <div>• Phím <kbd>1</kbd> / <kbd>2</kbd> đổi nhanh <strong>Sáng / Dark</strong>.</div>
                    <div>• Kéo thả để di chuyển, cuộn chuột để phóng to/thu nhỏ.</div>
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Full-Bleed Diagram Canvas */}
          <div className="sr-stage-canvas">{frame}</div>

          {/* Bottom-Center Presentation Spotlight Bar */}
          {spotlight && (
            <div className="sr-stage-pill sr-stage-spotlight" role="status">
              <span className="sr-stage-pulse" aria-hidden="true" />
              <span className="sr-stage-spot-text">
                Đang rọi: <strong>{spotlight.label}</strong> · {spotlight.inCount} đầu vào · {spotlight.outCount} đầu ra
              </span>
              <button
                type="button"
                className="sr-stage-spot-primary"
                onClick={() => {
                  openSelection(spotlight.id)
                  setStageEvidenceOpen(v => !v)
                }}
              >
                {stageEvidenceOpen ? 'Ẩn bằng chứng' : 'Xem bằng chứng'}
              </button>
              <button type="button" className="sr-stage-spot-close" onClick={clearStageSpotlight}>
                Bỏ rọi (Esc)
              </button>
            </div>
          )}

          {/* Optional Slide-Over Evidence Drawer (only when user clicks "Xem bằng chứng") */}
          {stageEvidenceOpen && selected && (
            <div className="sr-stage-drawer">
              <EvidenceInspector
                doc={doc}
                node={node}
                edge={edge}
                proofs={proofs}
                activeProofId={activeProofId}
                source={source}
                outgoing={outgoing}
                incoming={incoming}
                onSelectProof={proof => void read(proof)}
                onSelectTarget={(id, focusOpts) => {
                  openSelection(id)
                  focusInDiagram(focusOpts)
                }}
                onClose={() => setStageEvidenceOpen(false)}
              />
            </div>
          )}
        </div>
      )}
    </dialog>
  </section>
}
