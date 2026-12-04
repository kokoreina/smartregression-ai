import { progressLabel } from '../../../content/presentation'
import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { useSearchParams } from 'react-router-dom'
import type { components } from '../../../types/generated'
import { AccountError, productRequest } from '../../auth/authClient'
import { useRepositorySync } from '../../projects/repositorySyncContext'
import './systemArchitecture.css'

type View = components['schemas']['SystemArchitectureView']
type Document = components['schemas']['SystemDocument']
type Render = components['schemas']['SystemRender']
type Job = components['schemas']['SystemJob']
type Source = components['schemas']['SourceRange']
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
  return <div className="system-architecture">
    <header className="system-heading"><div><div className="system-heading-meta"><span className="repo-eyebrow">HIỂU HỆ THỐNG</span>{originBadge && <span className={`system-origin-badge${doc?.origin !== 'static' ? ' is-ai' : ''}`}>{originBadge}</span>}</div><h2>Kiến trúc tổng thể dự án</h2><p>Các phần chính phối hợp thế nào? Chọn nhóm hoặc đường đi để xem bằng chứng.</p></div>
      {doc && <details><summary>Thông tin phiên bản</summary><p>Nhánh {value?.default_branch} · <code>{doc.commit}</code></p><p>Dựa trên mã nguồn và tài liệu đã đọc.</p></details>}</header>
    {(error || refreshError) && <p className="system-notice is-error" role="alert">{error || refreshError}</p>}
    {historical && <p className="system-notice">Đang xem phiên bản đã lưu. <button onClick={() => setParams(old => { const next=new URLSearchParams(old);next.delete('artifact_commit');return next })}>Về tổng quan hiện tại</button></p>}
    {value?.update_available && !historical && <p className="system-notice">Có bản cập nhật cho sơ đồ. Sơ đồ đang xem vẫn giữ nguyên.<button disabled={busy || active || archived} onClick={() => void prepare((value.current_commit ?? value.document?.commit)!)}>Đọc và cập nhật kiến trúc</button></p>}
    {value?.job && (active || ['failed','interrupted'].includes(value.job.status)) && <section className="system-progress" aria-label="Tiến độ kiến trúc"><strong>{progressLabel(value.job.status, value.job.phase)}</strong><p>{value.job.processed}/{value.job.total} {value.job.phase.includes('AI') ? 'gói' : 'file'}</p>{active && <progress value={value.job.total ? value.job.processed : undefined} max={value.job.total || 1} />}
      {!active && <><p>Dữ liệu đã xử lý và sơ đồ trước đó vẫn còn.</p><button disabled={busy || archived} onClick={() => void resume()}>Tiếp tục từ dữ liệu đã lưu</button><details><summary>Chi tiết lỗi</summary><code>{value.job.error_code}</code></details></>}</section>}
    {!doc && !active && <p role="status">{archived ? 'Chưa có kiến trúc đã lưu cho dự án này.' : 'Đang xác định phiên bản và đọc dự án…'}</p>}
    {scope && <p className="system-notice">Đang xem sâu: <code>{scope}</code> <button onClick={()=>chooseScope('')}>Về tổng quan dự án</button></p>}
    {doc && <>{doc.readiness==='inventory' ? <p role="status">Bản đồ đã sẵn sàng; đang đọc mã và cấu hình để dựng sơ đồ có bằng chứng.</p> : <NativeSystemDiagram key={`${doc.commit}:${doc.revision}:${doc.scope}:${doc.context_hash}:${doc.origin}`} doc={doc} project={project} />}
      <details className="system-coverage"><summary>Phạm vi và giới hạn · {doc.coverage.read_files ?? doc.coverage.indexed_files}/{doc.coverage.eligible_files} file được đọc</summary><p>{doc.coverage.inventory_entries} mục trong cây Git · {doc.coverage.ast_files} file được đọc cú pháp · {doc.coverage.indexed_files} file dùng làm căn cứ kiến trúc.</p>{!doc.coverage.inventory_complete && <p>Cây repo chưa được đọc hết trong giới hạn hiện tại. Hãy mở sâu từng phần.</p>}{doc.coverage.unresolved?.map((line,i)=><p key={i}>{line}</p>)}{(doc.coverage.unsupported_files?.length ?? 0)>0 && <p>{doc.coverage.unsupported_files?.length ?? 0} file được đọc như văn bản, chưa có parser chuyên sâu.</p>}{doc.coverage.partial && <strong>Chưa phân tích hết phạm vi dự án.</strong>}<ul>{Object.entries(doc.coverage.skipped ?? {}).map(([reason,count]) => <li key={reason}>{count} file · {reason}</li>)}{(doc.limitations ?? []).map((item,i)=><li key={i}>{item}</li>)}</ul><p>Repository: {doc.repository_url}<br/>Commit: <code>{doc.commit}</code></p></details>
    </>}
  </div>
}

function NativeSystemDiagram({ doc, project }: { doc: Document; project: string }) {
  const [params,setParams] = useSearchParams(), [loaded,setLoaded] = useState<{key:string;value:Render} | null>(null), [error,setError] = useState('')
  const [retry,setRetry] = useState(0), [selected,setSelected] = useState(''), [source,setSource] = useState<Source | null>(null), [activeProofId,setActiveProofId] = useState(''), [expanded,setExpanded] = useState(false)
  const sourceFlight = useRef(0)
  const iframe = useRef<HTMLIFrameElement>(null), dialog = useRef<HTMLDialogElement>(null), expandButton = useRef<HTMLButtonElement>(null)
  const filteredViews = doc.views.filter(v => v.id !== 'ci' && v.id !== 'local')
  const views = filteredViews.length ? filteredViews : doc.views
  const view = views.find(v=>v.id === params.get('architecture_view')) ?? views.find(v=>v.component_ids.length) ?? views[0]
  const group = doc.groups.some(g=>g.id === params.get('architecture_group') && g.component_ids.some(id=>view?.component_ids.includes(id))) ? params.get('architecture_group') : null
  const flow = doc.flows.find(f=>f.id === params.get('architecture_flow'))
  const node = doc.components.find(c=>c.id === selected), edge = doc.relationships.find(e=>e.id === selected)
  const proofs = (node?.evidence_ids ?? edge?.evidence_ids ?? []).map(id=>doc.evidence.find(e=>e.id===id)!).filter(Boolean)
  const outgoing = node ? doc.relationships.filter(e=>(!view || view.relationship_ids.includes(e.id)) && e.source===node.id) : []
  const incoming = node ? doc.relationships.filter(e=>(!view || view.relationship_ids.includes(e.id)) && e.target===node.id) : []
  const base = `/projects/${project}/architecture/system`
  const renderKey = `${base}:${doc.commit}:${doc.scope}:${doc.revision}:${doc.context_hash}:${doc.origin}:${view?.id}:${group}`
  const render = loaded?.key === renderKey ? loaded.value : null
  useEffect(()=>{
    let active=true
    productRequest<Render>(`${base}/render?commit=${doc.commit}&scope=${encodeURIComponent(doc.scope ?? '')}${doc.revision ? `&revision=${doc.revision}` : ''}&view=${view?.id ?? 'overview'}${group ? `&group=${group}` : ''}`).then(value=>{if(active){setLoaded({key:renderKey,value});setError('')}}).catch(cause=>{if(active)setError(message(cause))})
    return ()=>{active=false}
  },[base,doc.commit,doc.scope,doc.revision,doc.context_hash,doc.origin,view?.id,group,renderKey,retry])
  const signal = useCallback(()=>{
    if(!render || !iframe.current?.contentWindow)return
    const theme=document.documentElement.dataset.theme ?? (matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light')
    iframe.current.contentWindow.postMessage({type:'architecture-theme',nonce:render.nonce,theme},'*')
    const ids=flow ? [...new Set(doc.relationships.filter(e=>flow.relationship_ids.includes(e.id)).flatMap(e=>[e.source,e.target]))] : []
    iframe.current.contentWindow.postMessage({type:'architecture-focus',nonce:render.nonce,ids},'*')
  },[render,flow,doc.relationships])
  useEffect(()=>{ signal(); const observer=new MutationObserver(signal);observer.observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});return()=>observer.disconnect() },[signal])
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
  useEffect(()=>{ if(expanded) dialog.current?.showModal();else if(dialog.current?.open){dialog.current.close();expandButton.current?.focus()} },[expanded])
  function select(key:string,value:string){sourceFlight.current++;setSource(null);setActiveProofId('');setSelected('');setParams(old=>{const next=new URLSearchParams(old);if(value)next.set(key,value);else next.delete(key);if(key==='architecture_view'){next.delete('architecture_group');next.delete('architecture_flow')}return next})}
  const frame=render?.html ? <iframe ref={iframe} title="Sơ đồ kiến trúc Archify" srcDoc={render.html} sandbox="allow-scripts allow-downloads allow-modals" onLoad={signal} /> : <p role="status">{render?.components===0 ? 'Chưa có thành phần đủ bằng chứng trong góc nhìn này.' : 'Đang bố trí sơ đồ kiến trúc…'}</p>
  return <section className="system-diagram" aria-label="Kiến trúc hệ thống có bằng chứng"><div className="system-toolbar">
    <label>Góc nhìn<select aria-label="Góc nhìn" value={view?.id ?? 'overview'} onChange={e=>select('architecture_view',e.target.value)}>{views.map(v=><option key={v.id} value={v.id}>{v.label}</option>)}</select></label>
    <label>Nhóm thành phần<select aria-label="Nhóm thành phần" value={group ?? ''} onChange={e=>select('architecture_group',e.target.value)}><option value="">Tất cả nhóm trong góc nhìn</option>{doc.groups.filter(g=>g.component_ids.some(id=>view?.component_ids.includes(id))).map(g=><option key={g.id} value={g.id}>{g.label}</option>)}</select></label>
    {doc.flows.length>0 && <label>Luồng cần tìm hiểu<select aria-label="Luồng cần tìm hiểu" value={flow?.id ?? ''} onChange={e=>select('architecture_flow',e.target.value)}><option value="">Xem tất cả quan hệ</option>{doc.flows.map(f=><option key={f.id} value={f.id}>{f.label}</option>)}</select></label>}
    <button ref={expandButton} onClick={()=>setExpanded(true)}>Phóng to kiến trúc</button>
  </div><p className="system-caption">{view?.description} · Khung màu là nhóm chức năng; không mặc nhiên là ranh giới mạng. Nét đứt là cấu hình hoặc AI suy luận; nhãn trên đường nối cho biết loại. Suy luận chưa phải hành vi được xác minh.</p>
    {error && <p role="alert" className="system-notice is-error">{error}<button onClick={()=>setRetry(n=>n+1)}>Thử hiển thị lại</button></p>}
    {render?.truncated && <p className="system-notice">Đang hiển thị tối đa 150 thành phần. Chọn nhóm để xem phần còn lại.</p>}
    <div className={`system-layout${selected ? ' has-inspector':''}`}><div className="system-native">{!expanded && frame}</div>
    {selected && <aside className="system-inspector"><button onClick={()=>{sourceFlight.current++;setSelected('');setSource(null);setActiveProofId('')}}>Đóng chi tiết</button><h3>{node?.label ?? edge?.label}</h3><p>{node?.role ?? edge?.condition}</p>{node && <p>{node.technology} · {node.basis==='source'?'Tìm thấy trong mã':node.basis==='configuration'?'Được khai báo trong cấu hình':'Mô tả trong tài liệu'}</p>}{edge && <div className="system-edge-endpoints"><button onClick={()=>{openSelection(edge.source);focusInDiagram({nodeId:edge.source})}}>Từ: {doc.components.find(c=>c.id===edge.source)?.label}</button><button onClick={()=>{openSelection(edge.target);focusInDiagram({nodeId:edge.target})}}>Đến: {doc.components.find(c=>c.id===edge.target)?.label}</button></div>}
      <p><strong>{(node?.assessment ?? edge?.assessment)==='inferred'?'AI suy luận — cần kiểm chứng':(node?.assessment ?? edge?.assessment)==='documented'?'Được mô tả trong tài liệu':'Quan sát từ mã hoặc cấu hình'}</strong></p>
      {node && (outgoing.length > 0 || incoming.length > 0) && <div className="system-links">
        {outgoing.length > 0 && <><h4>Đường dẫn đi ra ({outgoing.length})</h4><ul className="system-link-list">{outgoing.map(rel=><li key={rel.id}><button onClick={()=>{openSelection(rel.id);focusInDiagram({edgeId:rel.id,fromId:rel.source,toId:rel.target})}}><span>OUT → {doc.components.find(c=>c.id===rel.target)?.label}</span><small>{rel.label}</small></button></li>)}</ul></>}
        {incoming.length > 0 && <><h4>Đường dẫn đi vào ({incoming.length})</h4><ul className="system-link-list">{incoming.map(rel=><li key={rel.id}><button onClick={()=>{openSelection(rel.id);focusInDiagram({edgeId:rel.id,fromId:rel.source,toId:rel.target})}}><span>IN ← {doc.components.find(c=>c.id===rel.source)?.label}</span><small>{rel.label}</small></button></li>)}</ul></>}
      </div>}
      <h4>Bằng chứng</h4>{proofs.map(proof=><div key={proof.id} className={proof.id===activeProofId ? 'system-proof is-active' : 'system-proof'}><div className="system-proof-head"><code>{proof.path}:{proof.line_start}–{proof.line_end}</code>{proof.id===activeProofId && <span className="system-proof-active-badge">Đang hiển thị</span>}</div><button type="button" onClick={()=>void read(proof)}>Mở bằng chứng trong nguồn</button></div>)}{source && <pre tabIndex={0}>{source.content}</pre>}</aside>}</div>
    <dialog ref={dialog} className="system-fullscreen" onCancel={()=>setExpanded(false)}><button onClick={()=>setExpanded(false)}>Thu gọn kiến trúc</button>{expanded && frame}</dialog>
    {flow && <p className="system-notice">{flow.description}</p>}
    <details className="system-accessible"><summary>Danh sách thành phần và quan hệ — dùng bàn phím</summary><ul>{doc.components.filter(c=>view?.component_ids.includes(c.id)).map(c=><li key={c.id}><button onClick={()=>{openSelection(c.id);focusInDiagram({nodeId:c.id})}}>{c.label} · {c.technology}</button></li>)}</ul><h4>Quan hệ</h4><ul>{doc.relationships.filter(e=>view?.relationship_ids.includes(e.id)).map(e=><li key={e.id}><button onClick={()=>{openSelection(e.id);focusInDiagram({edgeId:e.id,fromId:e.source,toId:e.target})}}>{doc.components.find(c=>c.id===e.source)?.label} → {e.label} → {doc.components.find(c=>c.id===e.target)?.label}</button></li>)}</ul></details>
  </section>
}
