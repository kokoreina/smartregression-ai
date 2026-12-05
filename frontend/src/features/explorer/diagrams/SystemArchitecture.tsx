import { progressLabel } from '../../../content/presentation'
import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { useSearchParams } from 'react-router-dom'
import type { components } from '../../../types/generated'
import { AccountError, productRequest } from '../../auth/authClient'
import { useRepositorySync } from '../../projects/repositorySyncContext'
import { ArchitectureToolbar, type ArchitectureVersionInfo } from './ArchitectureToolbar'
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
  if (isMessagingComponent(comp)) return 'Event Bus'
  if (isGatewayComponent(comp)) return comp.technology !== 'Docker service' ? `Gateway · ${comp.technology}` : 'ALB / Nginx / Gateway'
  if (comp.category === 'frontend') return 'Web / Frontend'
  if (comp.category === 'worker') return 'Worker / Consumer'
  if (comp.category === 'external') return 'Dịch vụ ngoài'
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
    setParams(old=>{const next=new URLSearchParams(old);if(path)next.set('architecture_scope',path);else next.delete('architecture_scope');next.delete('architecture_view');next.delete('architecture_group');next.delete('architecture_flow');return next})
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
  return <div className="system-architecture">
    {(error || refreshError) && <p className="system-notice is-error" role="alert">{error || refreshError}</p>}
    {historical && <p className="system-notice">Đang xem phiên bản đã lưu. <button onClick={() => setParams(old => { const next=new URLSearchParams(old);next.delete('artifact_commit');return next })}>Về tổng quan hiện tại</button></p>}
    {value?.update_available && !historical && <p className="system-notice">Có bản cập nhật cho sơ đồ. Sơ đồ đang xem vẫn giữ nguyên.<button disabled={busy || active || archived} onClick={() => void prepare((value.current_commit ?? value.document?.commit)!)}>Đọc và cập nhật kiến trúc</button></p>}
    {value?.job && (active || ['failed','interrupted'].includes(value.job.status)) && <section className="system-progress" aria-label="Tiến độ kiến trúc"><strong>{progressLabel(value.job.status, value.job.phase)}</strong><p>{value.job.processed}/{value.job.total} {value.job.phase.includes('AI') ? 'gói' : 'file'}</p>{active && <progress value={value.job.total ? value.job.processed : undefined} max={value.job.total || 1} />}
      {!active && <><p>Dữ liệu đã xử lý và sơ đồ trước đó vẫn còn.</p><button disabled={busy || archived} onClick={() => void resume()}>Tiếp tục từ dữ liệu đã lưu</button><details><summary>Chi tiết lỗi</summary><code>{value.job.error_code}</code></details></>}</section>}
    {!doc && !active && <p role="status">{archived ? 'Chưa có kiến trúc đã lưu cho dự án này.' : 'Đang xác định phiên bản và đọc dự án…'}</p>}
    {scope && <p className="system-notice">Đang xem sâu: <code>{scope}</code> <button onClick={()=>chooseScope('')}>Về tổng quan dự án</button></p>}
    {doc && <>{doc.readiness==='inventory' ? <p role="status">Bản đồ đã sẵn sàng; đang đọc mã và cấu hình để dựng sơ đồ có bằng chứng.</p> : <NativeSystemDiagram key={`${doc.commit}:${doc.revision}:${doc.scope}:${doc.context_hash}:${doc.origin}`} doc={doc} project={project} versionInfo={versionInfo!} updateTrigger={value?.update_available && !historical ? { disabled: busy || active || archived, onUpdate: () => void prepare((value.current_commit ?? value.document?.commit)!) } : undefined} />}<ScopeBrowser project={project} commit={doc.commit} scope={scope} disabled={busy || active || archived} onChoose={chooseScope}/></>}
  </div>
}

function ScopeBrowser({project,commit,scope,disabled,onChoose}:{project:string;commit:string;scope:string;disabled:boolean;onChoose:(path:string)=>void}) {
  type Inventory=components['schemas']['SystemInventory']
  const url=`/projects/${project}/architecture/system/inventory?`+new URLSearchParams({commit,scope,limit:'100'})
  const [loaded,setLoaded]=useState<{url:string;data:Inventory}|null>(null),[error,setError]=useState('')
  useEffect(()=>{let active=true;productRequest<Inventory>(url).then(data=>{if(active){setLoaded({url,data});setError('')}}).catch(()=>{if(active)setError('Hãy cập nhật bản phân tích để duyệt thư mục của phiên bản này.')});return()=>{active=false}},[url])
  const data=loaded?.url===url?loaded.data:null
  const dirs=(data?.entries ?? []).filter(e=>e.kind==='directory' && e.path!==scope && String(e.path).split('/').slice(0,-1).join('/')===scope)
  async function more(){if(!data?.next_cursor)return;try{setLoaded({url,data:await productRequest<Inventory>(url+'&cursor='+data.next_cursor)})}catch{setError('Chưa đọc được trang thư mục tiếp theo.')}}
  return <details className="system-scope-browser"><summary>Khám phá theo thư mục</summary><p>Mở sâu một phần nếu repo lớn hoặc chưa được nhận diện. Đọc nguồn không tự gọi AI.</p>{error && <p role="status">{error}</p>}<ul>{dirs.map(e=><li key={String(e.path)}><code>{String(e.path)}</code><button disabled={disabled} onClick={()=>onChoose(String(e.path))}>Đọc sâu thư mục này</button></li>)}</ul>{data?.next_cursor && <button onClick={()=>void more()}>Xem trang thư mục tiếp theo</button>}{data && !data.complete && <p>Danh sách trong giới hạn thông tin dự án hiện tại; chưa duyệt hết repo.</p>}</details>
}

function NativeSystemDiagram({ doc, project, versionInfo, updateTrigger }: { doc: Document; project: string; versionInfo: ArchitectureVersionInfo; updateTrigger?: { disabled: boolean; onUpdate: () => void } }) {
  const [params,setParams] = useSearchParams(), [loaded,setLoaded] = useState<{key:string;value:Render} | null>(null), [error,setError] = useState('')
  const [retry,setRetry] = useState(0), [selected,setSelected] = useState(''), [source,setSource] = useState<Source | null>(null), [activeProofId,setActiveProofId] = useState(''), [expanded,setExpanded] = useState(false)
  const sourceFlight = useRef(0)
  const iframe = useRef<HTMLIFrameElement>(null), dialog = useRef<HTMLDialogElement>(null)
  const filteredViews = doc.views.filter(v => v.id !== 'ci' && v.id !== 'local')
  const views = filteredViews.length ? filteredViews : doc.views
  const view = views.find(v=>v.id === params.get('architecture_view')) ?? views.find(v=>v.component_ids.length) ?? views[0]
  const group = doc.groups.some(g=>g.id === params.get('architecture_group') && g.component_ids.some(id=>view?.component_ids.includes(id))) ? params.get('architecture_group') : null
  const flow = doc.flows.find(f=>f.id === params.get('architecture_flow'))
  const node = doc.components.find(c=>c.id === selected), edge = doc.relationships.find(e=>e.id === selected)
  const proofs = (node?.evidence_ids ?? edge?.evidence_ids ?? []).map(id=>doc.evidence.find(e=>e.id===id)!).filter(Boolean)
  const outgoing = node ? doc.relationships.filter(e=>(!view || view.relationship_ids.includes(e.id)) && e.source===node.id) : []
  const incoming = node ? doc.relationships.filter(e=>(!view || view.relationship_ids.includes(e.id)) && e.target===node.id) : []
  const flowNodeIds = flow
    ? [...new Set(doc.relationships.filter(e => flow.relationship_ids.includes(e.id)).flatMap(e => [e.source, e.target]))]
    : []
  const base = `/projects/${project}/architecture/system`
  const renderKey = `${base}:${doc.commit}:${doc.scope}:${doc.revision}:${doc.context_hash}:${doc.origin}:${view?.id}:${group}`
  const render = loaded?.key === renderKey ? loaded.value : null
  useEffect(()=>{
    let active=true
    productRequest<Render>(`${base}/render?commit=${doc.commit}&scope=${encodeURIComponent(doc.scope ?? '')}${doc.revision ? `&revision=${doc.revision}` : ''}&view=${view?.id ?? 'overview'}${group ? `&group=${group}` : ''}`).then(value=>{if(active){setLoaded({key:renderKey,value});setError('')}}).catch(cause=>{if(active)setError(message(cause))})
    return ()=>{active=false}
  },[base,doc.commit,doc.scope,doc.revision,doc.context_hash,doc.origin,view?.id,group,renderKey,retry])
  const focusNodesKey = flowNodeIds.join(',')
  function postThemeSignal(nonce: string, force = false) {
    const win = iframe.current?.contentWindow
    if (!win) return
    const theme = document.documentElement.dataset.theme ?? (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')
    win.postMessage({ type: 'architecture-theme', nonce, theme, force }, '*')
  }
  function postFocusSignal(nonce: string, focusKey: string) {
    const win = iframe.current?.contentWindow
    if (!win) return
    const ids = focusKey ? focusKey.split(',') : []
    win.postMessage({ type: 'architecture-focus', nonce, ids }, '*')
  }
  const renderNonce = render?.nonce ?? ''
  useEffect(() => {
    if (!renderNonce) return
    postThemeSignal(renderNonce, false)
    const observer = new MutationObserver(() => postThemeSignal(renderNonce, true))
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] })
    return () => observer.disconnect()
  }, [renderNonce])
  useEffect(() => {
    if (!renderNonce) return
    postFocusSignal(renderNonce, focusNodesKey)
  }, [renderNonce, focusNodesKey])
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
      if(event.data.type==='architecture-close'){setExpanded(false);return}
      if(event.data.type==='architecture-fullscreen'){setExpanded(prev => !prev);return}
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
  },[render,doc.components,doc.relationships,openSelection])
  useEffect(()=>{ if(expanded) dialog.current?.showModal();else if(dialog.current?.open){dialog.current.close()} },[expanded])
  function select(key:string,value:string){sourceFlight.current++;setSource(null);setActiveProofId('');setSelected('');setParams(old=>{const next=new URLSearchParams(old);if(value)next.set(key,value);else next.delete(key);if(key==='architecture_view'){next.delete('architecture_group');next.delete('architecture_flow')}return next})}
  const frame=render?.html ? <iframe ref={iframe} title="Sơ đồ kiến trúc Archify" srcDoc={render.html} sandbox="allow-scripts allow-downloads allow-modals" onLoad={() => { if (renderNonce) { postThemeSignal(renderNonce, false); postFocusSignal(renderNonce, focusNodesKey) } }} /> : <p role="status">{render?.components===0 ? 'Chưa có thành phần đủ bằng chứng trong góc nhìn này.' : 'Đang bố trí sơ đồ kiến trúc…'}</p>
  const componentObjById = new Map(doc.components.map(c => [c.id, c]))
  const relById = new Map(doc.relationships.map(e => [e.id, e]))
  const flowLabelCounts = new Map<string, number>()
  for (const item of doc.flows) flowLabelCounts.set(item.label, (flowLabelCounts.get(item.label) ?? 0) + 1)
  function flowSteps(item: Document['flows'][number]): ComponentItem[] {
    const ordered: ComponentItem[] = []
    const seen = new Set<string>()
    for (const rid of item.relationship_ids) {
      const rel = relById.get(rid)
      if (!rel) continue
      const src = componentObjById.get(rel.source)
      const dst = componentObjById.get(rel.target)
      if (src && !seen.has(src.id)) { seen.add(src.id); ordered.push(src) }
      if (dst && !seen.has(dst.id)) { seen.add(dst.id); ordered.push(dst) }
    }
    return ordered
  }
  function flowChain(item: Document['flows'][number]): string {
    const steps = flowSteps(item)
    if (!steps.length) return ''
    const names = steps.map(c => isCacheComponent(c) ? `${c.label} (Cache)` : isGatewayComponent(c) && c.technology !== 'Docker service' ? `${c.label} (${c.technology})` : c.label)
    return names.length <= 4 ? names.join(' → ') : `${names.slice(0, 4).join(' → ')} (+${names.length - 4})`
  }
  function flowOptionLabel(item: Document['flows'][number]): string {
    if (item.label.includes('→')) return item.label
    const chain = flowChain(item)
    if (!chain) return item.label
    if ((flowLabelCounts.get(item.label) ?? 0) > 1 || item.label === 'Luồng yêu cầu API') return chain
    return `${item.label} · ${chain}`
  }
  const activeFlowSteps = flow ? flowSteps(flow) : []
  const standaloneComponents = (() => {
    if (view?.id !== 'overview' || group) return []
    const viewRels = doc.relationships.filter(e => view.relationship_ids.includes(e.id))
    if (viewRels.length < 2) return []
    const linked = new Set(viewRels.flatMap(e => [e.source, e.target]))
    return doc.components.filter(c => view.component_ids.includes(c.id) && !linked.has(c.id))
  })()
  const defaultViewId = (views.find(v => v.component_ids.length) ?? views[0])?.id ?? 'overview'
  const viewGroups = doc.groups.filter(g => g.component_ids.some(id => view?.component_ids.includes(id)))
  const activeGroupObj = group ? viewGroups.find(g => g.id === group) : undefined
  const totalViewRels = view?.relationship_ids.length ?? 0
  const groupRelCount = activeGroupObj
    ? doc.relationships.filter(
        e =>
          (!view || view.relationship_ids.includes(e.id)) &&
          (activeGroupObj.component_ids.includes(e.source) || activeGroupObj.component_ids.includes(e.target)),
      ).length
    : totalViewRels
  const isOverviewTruncated = view?.id === 'overview' && !group && !flow && totalViewRels > 30
  const relationInfo = {
    isTruncated: isOverviewTruncated,
    shownCount: isOverviewTruncated ? 30 : groupRelCount,
    totalCount: groupRelCount,
    isFlowFiltered: Boolean(flow),
    flowLabel: flow ? flowOptionLabel(flow) : undefined,
    flowStepCount: activeFlowSteps.length,
    groupLabel: activeGroupObj?.label,
  }
  function resetFilters() {
    sourceFlight.current++
    setSource(null)
    setActiveProofId('')
    setSelected('')
    setParams(old => {
      const next = new URLSearchParams(old)
      next.delete('architecture_view')
      next.delete('architecture_group')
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
      groups={viewGroups.map(g => ({
        id: g.id,
        label: g.label,
        description: `${g.component_ids.length} thành phần`,
      }))}
      activeGroupId={group ?? ''}
      flows={doc.flows.map(f => ({
        id: f.id,
        label: flowOptionLabel(f),
        shortLabel: f.label,
        description: f.description || `${f.relationship_ids.length} bước kết nối`,
      }))}
      activeFlowId={flow?.id ?? ''}
      relationInfo={relationInfo}
      versionInfo={versionInfo}
      viewDescription={view?.description ?? ''}
      updateTrigger={updateTrigger}
      onSelectView={id => select('architecture_view', id)}
      onSelectGroup={id => select('architecture_group', id)}
      onSelectFlow={id => select('architecture_flow', id)}
      onResetAll={resetFilters}
    />
    {flow && <div className="system-flow-banner">
      <div className="system-flow-banner-body">
        <strong>Đang lọc luồng: {flowOptionLabel(flow)}</strong>
        <span>{flow.description}</span>
        {activeFlowSteps.length > 0 && <div className="system-flow-pills">
          {activeFlowSteps.map((step, idx) => <span key={step.id} className="system-flow-pill-wrap">
            {idx > 0 && <span className="system-flow-pill-arrow" aria-hidden="true">→</span>}
            <button type="button" className={`system-flow-pill${isCacheComponent(step) ? ' is-cache' : isDatabaseComponent(step) ? ' is-db' : isMessagingComponent(step) ? ' is-mq' : isGatewayComponent(step) ? ' is-gw' : ''}`} onClick={() => { openSelection(step.id); focusInDiagram({ nodeId: step.id }) }}>
              <small>{componentRoleBadge(step)}</small>
              <strong>{step.label}</strong>
            </button>
          </span>)}
        </div>}
      </div>
      <button type="button" onClick={()=>select('architecture_flow','')}>Xem lại toàn bộ sơ đồ</button>
    </div>}
    {error && <p role="alert" className="system-notice is-error">{error}<button onClick={()=>setRetry(n=>n+1)}>Thử hiển thị lại</button></p>}
    {render?.truncated && <p className="system-notice">Đang hiển thị tối đa 150 thành phần. Chọn nhóm để xem phần còn lại.</p>}
    <div className={`system-layout${selected ? ' has-inspector':''}`}><div className="system-native">{!expanded && frame}</div>
    {selected && <aside className="system-inspector"><button onClick={()=>{sourceFlight.current++;setSelected('');setSource(null);setActiveProofId('')}}>Đóng chi tiết</button><h3>{node?.label ?? edge?.label}</h3><p>{node?.role ?? edge?.condition}</p>{node && <p>{node.technology} · {node.basis==='source'?'Tìm thấy trong mã':node.basis==='configuration'?'Được khai báo trong cấu hình':'Mô tả trong tài liệu'}</p>}{edge?.protocol && <p><strong>Giao thức giao tiếp: {edge.protocol}</strong></p>}{edge && <div className="system-edge-endpoints"><button onClick={()=>{openSelection(edge.source);focusInDiagram({nodeId:edge.source})}}>Từ: {doc.components.find(c=>c.id===edge.source)?.label}</button><button onClick={()=>{openSelection(edge.target);focusInDiagram({nodeId:edge.target})}}>Đến: {doc.components.find(c=>c.id===edge.target)?.label}</button></div>}
      {node && (outgoing.length > 0 || incoming.length > 0) && <div className="system-links">
        {outgoing.length > 0 && <><h4>Đường dẫn đi ra ({outgoing.length})</h4><ul className="system-link-list">{outgoing.map(rel=><li key={rel.id}><button onClick={()=>{openSelection(rel.id);focusInDiagram({edgeId:rel.id,fromId:rel.source,toId:rel.target})}}><span>OUT → {doc.components.find(c=>c.id===rel.target)?.label}</span><small>{rel.label}</small></button></li>)}</ul></>}
        {incoming.length > 0 && <><h4>Đường dẫn đi vào ({incoming.length})</h4><ul className="system-link-list">{incoming.map(rel=><li key={rel.id}><button onClick={()=>{openSelection(rel.id);focusInDiagram({edgeId:rel.id,fromId:rel.source,toId:rel.target})}}><span>IN ← {doc.components.find(c=>c.id===rel.source)?.label}</span><small>{rel.label}</small></button></li>)}</ul></>}
      </div>}
      <h4>Bằng chứng</h4>{proofs.map(proof=><div key={proof.id} className={proof.id===activeProofId ? 'system-proof is-active' : 'system-proof'}><div className="system-proof-head"><code>{proof.path}:{proof.line_start}–{proof.line_end}</code>{proof.id===activeProofId && <span className="system-proof-active-badge">Đang hiển thị</span>}</div><button type="button" onClick={()=>void read(proof)}>Mở bằng chứng trong nguồn</button></div>)}{source && <pre tabIndex={0}>{source.content}</pre>}</aside>}</div>
    <dialog ref={dialog} className="system-fullscreen" onCancel={()=>setExpanded(false)}><button onClick={()=>setExpanded(false)}>Thu gọn kiến trúc</button>{expanded && frame}</dialog>
    {standaloneComponents.length > 0 && <div className="system-standalone"><span>Thành phần chạy riêng / chưa có liên kết trực tiếp ({standaloneComponents.length}):</span><div className="system-standalone-chips">{standaloneComponents.map(item => <button key={item.id} type="button" className={selected === item.id ? 'is-selected' : ''} onClick={() => openSelection(item.id)}>{item.label} <small>· {item.technology}</small></button>)}</div></div>}
  </section>
}
