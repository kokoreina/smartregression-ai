import { useEffect, useRef, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import type { components } from '../../types/generated'
import { productRequest } from '../auth/authClient'
import { useAuth } from '../auth/authContext'
import './chatbot.css'

type Guide = components['schemas']['ChatbotGuide']
type Project = components['schemas']['Project']
type Thread = components['schemas']['AssistantThread']
type Reply = components['schemas']['AssistantReply']
type Message = components['schemas']['AssistantMessage']
type Quota = components['schemas']['AiQuota']
type Entry = { id: string; question: string; text: string; reply?: Reply; ai?: Message['ai']; pending?: boolean }
const failure = (cause: unknown) => cause instanceof Error ? cause.message : 'Chưa hoàn tất yêu cầu. Hãy thử lại.'
const providerFailure: Record<string, string> = {
  provider_transport: 'Gemini chưa phản hồi do kết nối hoặc dịch vụ chậm.',
  provider_timeout: 'Gemini phản hồi quá chậm.',
  provider_unavailable: 'Gemini hiện quá tải.',
  provider_budget: 'Ngữ cảnh hoặc ngân sách vượt giới hạn. Hãy thu hẹp câu hỏi.',
  provider_configuration: 'Gemini chưa được cấu hình phù hợp. Hãy liên hệ người vận hành.',
  provider_auth: 'Gemini chưa xác thực được cấu hình. Hãy liên hệ người vận hành.',
  provider_permission: 'Cấu hình hiện tại chưa có quyền truy cập model.',
  provider_quota: 'Gemini đang giới hạn lượt gọi. Hãy kiểm tra quota trước khi thử lại.',
  provider_invalid_output: 'Câu trả lời Gemini chưa đạt kiểm tra dữ liệu hoặc bằng chứng.',
}

function Widget({ verified }: { verified: boolean }) {
  const location = useLocation()
  const routeProject = location.pathname.match(/\/projects\/([^/]+)/)?.[1] ?? ''
  const [open, setOpen] = useState(false)
  const [expanded, setExpanded] = useState(false)
  const [quota, setQuota] = useState<Quota | null>(null)
  const [guide, setGuide] = useState<Guide | null>(null)
  const [projects, setProjects] = useState<Project[]>([])
  const [projectId, setProject] = useState(routeProject)
  const [topic, setTopic] = useState<'repository' | 'changes'>('repository')
  const [question, setQuestion] = useState('')
  const [useAi, setAi] = useState(false)
  const [allowFallback, setFallback] = useState(true)
  const [allowSource, setSource] = useState(false)
  const [entries, setEntries] = useState<Entry[]>([])
  const [preview, setPreview] = useState<{ signature: string; value: Reply } | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [threadCommit, setThreadCommit] = useState('')
  const generation = useRef(0)
  const flight = useRef(false)
  const alive = useRef(true)
  const thread = useRef<{ project: string; value: Thread } | null>(null)
  const requestKey = useRef<{ signature: string; key: string } | null>(null)
  const launcher = useRef<HTMLButtonElement>(null)
  const input = useRef<HTMLTextAreaElement>(null)
  const transcript = useRef<HTMLDivElement>(null)
  const panel = useRef<HTMLElement>(null)
  const expandButton = useRef<HTMLButtonElement>(null)
  const project = projects.find(value => value.id === projectId)
  const signature = JSON.stringify({ projectId, topic, question })
  const prepared = preview?.signature === signature ? preview.value : null
  const ready = verified && !!project && !project.archived && !project.deleted

  useEffect(() => { alive.current = true; return () => { alive.current = false; generation.current += 1 } }, [])
  useEffect(() => {
    if (!open) return
    let active = true
    void productRequest<Guide>('/chatbot/guide').then(value => { if (active) setGuide(value) }).catch(cause => { if (active) setError(failure(cause)) })
    if (verified) void productRequest<components['schemas']['ProjectPage']>('/projects').then(value => { if (active) setProjects(value.items) }).catch(cause => { if (active) setError(failure(cause)) })
    if (verified) void productRequest<Quota>('/usage').then(value => { if (active) setQuota(value) }).catch(() => undefined)
    input.current?.focus()
    return () => { active = false }
  }, [open, verified])
  useEffect(() => { transcript.current?.scrollTo({ top: transcript.current.scrollHeight }) }, [entries, busy])
  useEffect(() => {
    if (!expanded || !open) return
    const shell = document.querySelector<HTMLElement>('.workspace-shell')
    const previousInert = shell?.inert ?? false
    const overflow = document.body.style.overflow
    if (shell) shell.inert = true
    document.body.style.overflow = 'hidden'
    expandButton.current?.focus()
    return () => { if (shell) shell.inert = previousInert; document.body.style.overflow = overflow }
  }, [expanded, open])

  function close() { setExpanded(false); setOpen(false); launcher.current?.focus() }
  function changeScope(value: string) {
    generation.current += 1; thread.current = null; requestKey.current = null
    setProject(value); setThreadCommit(''); setEntries([]); setPreview(null); setSource(false); setAi(false); setFallback(true); setQuestion(''); setError('')
  }
  function draft(value: string) { setQuestion(value); setPreview(null); setSource(false); input.current?.focus() }

  async function getThread() {
    if (thread.current?.project === projectId) return thread.current.value
    const base = `/projects/${projectId}/assistant`
    const commit = new URLSearchParams(location.search).get('commit')
    const overview = await productRequest<Reply>(`${base}/overview${commit && routeProject === projectId && /^[a-f0-9]{40}$/.test(commit) ? '?commit=' + commit : ''}`, 'POST', {})
    return productRequest<Thread>(`${base}/threads`, 'POST', { commit: overview.commit, title: 'Chatbot hỗ trợ', idempotency_key: crypto.randomUUID() })
  }
  async function ask(event?: React.FormEvent, previewOnly = false) {
    event?.preventDefault()
    if (flight.current || !question.trim() || !guide) return
    if (!ready) { setError('Hãy đăng nhập, xác thực email và chọn dự án đang hoạt động để hỏi về repository.'); return }
    if (useAi && quota?.can_request === false) { setError('Ngân sách AI được cấp trong ứng dụng đã hết. Đây không phải kết luận API key Google bị lỗi.'); return }
    flight.current = true; setBusy(true); setError('')
    const current = generation.current
    const active = () => alive.current && current === generation.current
    const entryId = crypto.randomUUID()
    const asked = question.trim()
    try {
      const currentThread = await getThread()
      if (!active()) return
      thread.current = { project: projectId, value: currentThread }
      setThreadCommit(currentThread.commit)
      const base = `/projects/${projectId}/assistant/threads/${currentThread.id}`
      const payload = { question: asked, action: topic === 'changes' ? 'changes' as const : 'chat' as const }
      const staticReply = await productRequest<Reply>(`${base}/preview`, 'POST', { ...payload, idempotency_key: crypto.randomUUID() })
      if (!active()) return
      if (previewOnly) { setPreview({ signature, value: staticReply }); setSource(false); return }
      setEntries(old => [...old, { id: entryId, question: asked, text: staticReply.summary, reply: staticReply, pending: useAi }].slice(-40))
      const body = { ...payload, use_llm: useAi, allow_model_fallback: useAi && allowFallback, allow_metadata_egress: useAi, allow_excerpt_egress: useAi && allowSource && !!prepared, excerpts: useAi && allowSource && prepared ? (prepared.excerpts ?? []).map(value => ({ path: value.path, start: value.line_start, end: value.line_end })) : [] }
      const digest = JSON.stringify({ projectId, thread: currentThread.id, ...body })
      if (requestKey.current?.signature !== digest) requestKey.current = { signature: digest, key: crypto.randomUUID() }
      let message = await productRequest<Message>(`${base}/messages`, 'POST', { ...body, idempotency_key: requestKey.current.key })
      if (!active()) return
      const update = () => setEntries(old => old.map(value => value.id === entryId ? { id: entryId, question: asked, text: message.reply.summary, reply: message.reply, ai: message.ai, pending: message.ai?.status === 'queued' || message.ai?.status === 'running' } : value))
      update()
      if (!message.ai || !['queued', 'running'].includes(message.ai.status)) draft('')
      for (let count = 0; count < 100 && message.ai && ['queued', 'running'].includes(message.ai.status); count++) {
        await new Promise(resolve => setTimeout(resolve, 1500))
        if (!active()) return
        const values = await productRequest<Message[]>(`${base}/messages`)
        const latest = values.find(value => value.id === message.id)
        if (!latest) throw new Error('Hội thoại không còn khả dụng. Hãy mở lại Trợ lý & thay đổi.')
        message = latest; update()
      }
      if (active() && message.ai && ['queued', 'running'].includes(message.ai.status)) setError('Yêu cầu vẫn đang xử lý. Mở Trợ lý & thay đổi để xem sau; không cần gửi lại.')
      else if (active()) draft('')
    } catch (cause) {
      if (active()) { setError(failure(cause)); setEntries(old => old.map(value => value.id === entryId ? { ...value, pending: false } : value)) }
    } finally {
      flight.current = false; if (alive.current) setBusy(false)
      void productRequest<Quota>('/usage').then(value => { if (active()) setQuota(value) }).catch(() => undefined)
    }
  }

  return <div className="chatbot-root">
    <button ref={launcher} className="chatbot-launcher" type="button" aria-label={open ? 'Đóng chatbot' : 'Mở chatbot hỗ trợ'} aria-expanded={open} aria-controls="smartregression-chatbot" onClick={() => open ? close() : setOpen(true)}>✦ <span>Hỏi trợ lý</span></button>
    {open && <section ref={panel} id="smartregression-chatbot" className={`chatbot-panel${expanded ? ' is-expanded' : ''}`} role={expanded ? 'dialog' : 'region'} aria-modal={expanded || undefined} aria-label="Chatbot SmartRegression" onKeyDown={event => {
      if (event.key === 'Escape') { event.stopPropagation(); if (expanded) { setExpanded(false); expandButton.current?.focus() } else close() }
      if (expanded && event.key === 'Tab') {
        const nodes = panel.current?.querySelectorAll<HTMLElement>('button:not(:disabled),a[href],input:not(:disabled),textarea:not(:disabled),select:not(:disabled),summary')
        const first = nodes?.[0]; const last = nodes?.[nodes.length - 1]
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus() }
        else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus() }
      }
    }}>
      <header className="chatbot-header"><div><h2>Trợ lý dự án</h2><p>{guide?.model ?? 'Đang tải…'}</p><p>{project ? `${project.title} · ${project.repository_url?.replace('https://github.com/', '') ?? ''}` : 'Chọn dự án để bắt đầu'}{threadCommit ? ` · ${threadCommit.slice(0, 8)}` : ''}</p></div><div className="chatbot-window-actions"><button ref={expandButton} type="button" aria-label={expanded ? 'Thu nhỏ chatbot' : 'Phóng to chatbot'} aria-expanded={expanded} onClick={() => setExpanded(value => !value)}><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden="true"><path d={expanded ? 'M4 9h5V4M15 4v5h5M20 15h-5v5M9 20v-5H4' : 'M9 4H4v5M15 4h5v5M20 15v5h-5M9 20H4v-5'} /></svg></button><button type="button" aria-label="Đóng chatbot" onClick={close}>×</button></div></header>
      <div className="chatbot-body" ref={transcript}>
        <p className="chatbot-welcome">{ready ? 'Chỉ hỏi về mã nguồn, chức năng và thay đổi của repo đã chọn. Câu trả lời dựa trên bằng chứng; chưa chạy test.' : 'Đăng nhập và chọn một dự án đang hoạt động trước khi nhập câu hỏi. Chatbot không trả lời câu hỏi ngoài repo đã chọn.'}</p>
        {ready && <div className="chatbot-suggestions">{['Repo này là gì?', 'Giải thích tổng quan và thứ tự đọc repository này', 'Các thay đổi của repo ảnh hưởng như thế nào?'].map(value => <button key={value} type="button" disabled={busy} onClick={() => { setTopic('repository'); draft(value) }}>{value}</button>)}</div>}
        {entries.map(entry => <article className="chatbot-turn" key={entry.id}><p className="chatbot-question"><strong>Bạn</strong>{entry.question}</p><div className="chatbot-answer"><strong>{entry.ai?.status === 'completed' ? `Gemini · ${entry.ai.result?.model ?? guide?.model}` : 'Hướng dẫn / phân tích tĩnh'}</strong><p>{entry.ai?.result?.status === 'completed' ? entry.ai.result.data?.summary : entry.text}</p>
          {entry.ai?.result?.data?.findings.map((finding, index) => <div key={index}><p>{finding.explanation}</p>{finding.evidence_ids.map(id => { const proof = entry.reply?.facts?.flatMap(fact => fact.evidence ?? []).find(value => value.id === id); return proof ? <Link key={id} to={`/app/projects/${projectId}?${new URLSearchParams({ section: 'explorer', commit: proof.commit, path: proof.path })}`}>{proof.path} · bằng chứng {id.slice(0, 8)}</Link> : <span key={id}>Bằng chứng {id.slice(0, 8)}</span> })}</div>)}
          {entry.pending && <p role="status">Gemini đang xử lý…</p>}
          {entry.ai?.status === 'completed' && entry.ai.result?.model?.startsWith('gemini-3.5-flash-lite') && <p role="status">Đã dùng model dự phòng vì Gemini 3.8 Flash quá tải.</p>}
          {entry.ai?.status === 'failed' && <p role="status">{providerFailure[entry.ai.result?.error_code ?? ''] ?? 'Gemini chưa trả lời được.'} Kết quả tĩnh vẫn ở đây; không tự gửi lại.</p>}
          {entry.ai?.result?.data && <ul>{entry.ai.result.data.limitations.map((text, index) => <li key={index}>{text}</li>)}</ul>}
          {entry.reply && <details><summary>Bằng chứng repo · {entry.reply.commit.slice(0, 8)}</summary><p>Ảnh hưởng tiềm năng theo phân tích tĩnh; chưa chạy test.</p>{(entry.reply.facts ?? []).map((fact, index) => <div key={index}><p>{fact.text}</p>{(fact.evidence ?? []).map(proof => <Link key={proof.id} to={`/app/projects/${projectId}?${new URLSearchParams({ section: 'explorer', commit: proof.commit, path: proof.path })}`}>{proof.path}{proof.line_start ? `:${proof.line_start}` : ''} · {proof.commit.slice(0, 8)}</Link>)}</div>)}<ul>{entry.reply.limitations.map((text, index) => <li key={index}>{text}</li>)}</ul></details>}
        </div></article>)}
        {guide && <details><summary>Hướng dẫn sử dụng cố định</summary>{guide.topics.map(value => <p key={value.id}><Link to={value.route}>{value.title}</Link> · {value.text}</p>)}</details>}
      </div>
      <form className="chatbot-form" aria-busy={busy} onSubmit={event => void ask(event)}>
        <div className="chatbot-fields"><label>Nội dung<select aria-label="Nội dung" value={topic} disabled={busy || !ready} onChange={event => { setTopic(event.target.value as typeof topic); setPreview(null); setSource(false) }}><option value="repository">Repository / giả sử sửa file</option><option value="changes">Thay đổi commit đã ghi nhận</option></select></label>
          {verified && <label>Dự án<select aria-label="Dự án cho chatbot" value={projectId} disabled={busy} onChange={event => changeScope(event.target.value)}><option value="">Chọn dự án</option>{projects.map(value => <option key={value.id} value={value.id}>{value.title}</option>)}</select></label>}</div>
        <label htmlFor="chatbot-question">Câu hỏi</label><textarea ref={input} id="chatbot-question" value={question} maxLength={600} rows={2} placeholder="Ví dụ: Nếu sửa src/payment.py thì ảnh hưởng file nào?" disabled={busy || !ready} onChange={event => draft(event.target.value)} />
        <label className="chatbot-consent"><input type="checkbox" checked={useAi} disabled={busy || !ready} onChange={event => setAi(event.target.checked)} />Dùng Gemini · đồng ý gửi câu hỏi và metadata dự án đã chọn.</label>
        {quota && ready && <p className="chatbot-quota" role="status">{quota.can_request ? `Còn ${quota.available_calls} lượt theo quota ứng dụng. Google có giới hạn riêng.` : 'Quota AI trong ứng dụng đã hết; vẫn xem được kết quả tĩnh. Không đồng nghĩa API key Google bị lỗi.'}</p>}
        {!verified && <p><Link to="/login">Đăng nhập</Link> và xác thực email để chọn dự án.</p>}
        {useAi && <><label className="chatbot-consent"><input type="checkbox" checked={allowFallback} disabled={busy || !ready} onChange={event => setFallback(event.target.checked)} />Cho phép dùng Gemini 3.5 Flash Lite nếu Gemini 3.8 Flash quá tải.</label><button type="button" disabled={busy || !projectId || !question.trim()} onClick={() => void ask(undefined, true)}>Xem bằng chứng trước khi gửi</button><p className="chatbot-hint">Chỉ gửi sau khi bấm Hỏi Gemini. Tối đa 3 lượt khi gặp lỗi quá tải; từng lượt đều tính quota. Mặc định không gửi source.</p></>}
        {prepared && <details className="chatbot-source"><summary>Preview source · {prepared.commit.slice(0, 8)}</summary>{(prepared.excerpts ?? []).map(value => <div key={value.path}><p>{value.path}:{value.line_start}–{value.line_end}</p><pre>{value.content}</pre></div>)}<label><input type="checkbox" disabled={busy} checked={allowSource} onChange={event => setSource(event.target.checked)} />Tôi đồng ý gửi đúng các trích đoạn đang hiển thị.</label></details>}
        {error && <p className="chatbot-error" role="alert">{error}</p>}
        <div className="chatbot-actions">{ready && <Link to={`/app/projects/${projectId}?section=assistant`}>Mở hội thoại đã lưu</Link>}<button className="primary-button" type="submit" disabled={busy || !question.trim() || !guide || !ready || (useAi && quota?.can_request === false)}>{busy ? 'Đang xử lý…' : useAi ? 'Hỏi Gemini' : 'Xem bằng chứng'}</button></div>
      </form>
    </section>}
  </div>
}

export function Chatbot() {
  const { state } = useAuth()
  const location = useLocation()
  const routeProject = location.pathname.match(/\/projects\/([^/]+)/)?.[1] ?? ''
  const commit = new URLSearchParams(location.search).get('commit') ?? ''
  return <Widget key={`${state.kind === 'user' ? state.user.id : 'public'}:${routeProject}:${commit}`} verified={state.kind === 'user' && state.user.verified} />
}
