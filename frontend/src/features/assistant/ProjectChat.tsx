import { useEffect, useRef, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import type { components } from '../../types/generated'
import { productRequest } from '../auth/authClient'
import { useAuth } from '../auth/authContext'
import { FormNotice } from '../auth/AuthViews'
import './projectChat.css'

type Project = components['schemas']['Project']
type Context = components['schemas']['ChatContext']
type Thread = components['schemas']['ChatThread']
type Message = components['schemas']['ChatMessage']
type Preview = components['schemas']['ChatConsentPreview']
type Answer = components['schemas']['ChatAnswer']
const failure = (cause: unknown) => cause instanceof Error ? cause.message : 'Chưa thể trả lời lúc này. Câu hỏi của bạn vẫn được giữ lại.'
const errors: Record<string, string> = {
  provider_unavailable: 'Dịch vụ đang bận. Hãy thử lại sau. Câu hỏi của bạn vẫn được giữ.',
  provider_transport: 'Kết nối bị gián đoạn khi chuẩn bị câu trả lời. Hãy thử lại sau.',
  provider_timeout: 'Trợ lý chưa trả lời kịp. Bạn có thể thử lại sau.',
  provider_auth: 'Trợ lý đang gặp vấn đề kết nối. Vui lòng liên hệ người quản lý ứng dụng.',
  provider_configuration: 'Trợ lý chưa sẵn sàng. Vui lòng liên hệ người quản lý ứng dụng.',
  provider_quota: 'Tạm thời chưa thể gửi thêm câu hỏi. Hãy quay lại sau.',
  provider_rate_limit: 'Trợ lý đang nhận quá nhiều yêu cầu. Bạn hãy chờ một lúc rồi gửi lại.',
  provider_budget: 'Câu hỏi cần đọc quá nhiều dữ liệu. Hãy hỏi rõ một chức năng hoặc phần của dự án.',
  provider_invalid_output: 'Chưa tạo được câu trả lời có đủ căn cứ. Hãy thử hỏi cụ thể hơn.',
}
const kinds = { existing: 'Đang có', modify: 'Cần sửa', add: 'Cần bổ sung', uncertain: 'Cần kiểm tra thêm' }
const quickHelpTopics = [
  {
    id: 'baseline',
    label: 'Baseline SHA là gì?',
    title: 'Baseline SHA là gì & lấy ở đâu?',
    text: 'Baseline SHA là mã định danh commit gốc gồm đúng 40 ký tự hex (0–9, a–f). Đây là bản chụp mã nguồn cố định dùng làm mốc đối chiếu để thử sửa file mà không chạm vào GitHub. Bạn có thể mở Khám phá dự án để nạp commit, hoặc bấm nút "Điền SHA gần nhất" ngay trên màn What-if.',
  },
  {
    id: 'input-mode',
    label: '3 Loại đầu vào What-If?',
    title: 'Cách chọn Loại đầu vào trong What-If',
    text: '• Mô tả thay đổi — giả thuyết: chỉ lưu ý tưởng bằng chữ để đối chiếu hoặc hỏi trợ lý, KHÔNG vẽ đồ thị.\n• Nội dung mới của một file: dán toàn bộ code mới của file để tạo Overlay tĩnh và so sánh đồ thị A/B.\n• Unified diff của một file: dán bản vá diff (--- / +++ / @@) khớp Baseline SHA để tạo Overlay tĩnh và so sánh A/B.',
  },
  {
    id: 'ab-steps',
    label: 'Quy trình 4 bước A/B',
    title: '4 bước sử dụng What-If & So sánh A/B',
    text: '① Mở Khám phá dự án để nạp dữ liệu phiên bản của commit gốc.\n② Vào What-if, điền Baseline SHA + Đường dẫn file, chọn Code mới hoặc Unified diff rồi lưu Phương án A.\n③ Giữ nguyên Baseline SHA đó, sửa theo hướng thứ hai rồi lưu Phương án B.\n④ Ở khung So sánh A/B bên phải, chọn A và B rồi bấm "So sánh hai phương án" để xem chênh lệch đồ thị.',
  },
  {
    id: 'impact-levels',
    label: 'Trực tiếp & gián tiếp?',
    title: 'Phân biệt ảnh hưởng trực tiếp, gián tiếp & 0 liên kết',
    text: '• Ảnh hưởng trực tiếp: file import trực tiếp file vừa sửa (cách 1 bước).\n• Ảnh hưởng gián tiếp: file phụ thuộc bắc cầu qua từ 2 bước trở lên.\n• 0 liên kết tĩnh: bình thường với file mới, entrypoint, tài liệu hoặc import động; các tham chiếu chưa giải được tách riêng ở mục Manh mối.\n• Đây là gợi ý ưu tiên kiểm thử hồi quy, không khẳng định file có lỗi.',
  },
  {
    id: 'ai-consent',
    label: 'Quyền gửi mã cho AI?',
    title: 'Cơ chế duyệt dữ liệu trước khi gửi trợ lý AI',
    text: 'Các màn xem tĩnh (Cấu trúc, Diff, Thay đổi & ảnh hưởng, What-if) không gọi AI. Khi hỏi Trợ lý dự án, hệ thống hiện danh sách file trong phạm vi để bạn duyệt một lần cho phiên bản commit đó (có thể tắt tùy chọn gửi trích đoạn mã nguồn) và thu hồi bất cứ lúc nào ở menu ••• → Quyền sử dụng dữ liệu.',
  },
] as const

function AnswerView({ value, message, project }: { value: Answer; message: Message; project: string }) {
  return <div className="chat-answer"><p>{value.summary}</p>{(value.changes ?? []).map((item, i) => <section key={i}><h3>{item.title}<span>{kinds[item.kind]}</span></h3><p>{item.explanation}</p></section>)}
    {!!(value.flow ?? []).length && <section><h3>{value.changes?.some(c => c.kind === 'add' || c.kind === 'modify') ? 'Luồng hoạt động đề xuất' : 'Cách các phần phối hợp'}</h3><ol>{(value.flow ?? []).map((v, i) => <li key={i}>{v}</li>)}</ol></section>}
    {!!(value.next_steps ?? []).length && <section><h3>Nên làm tiếp theo</h3><ol>{(value.next_steps ?? []).map((v, i) => <li key={i}>{v}</li>)}</ol></section>}
    {!!(value.limitations ?? []).length && <section><h3>Điểm cần làm rõ</h3><ul>{(value.limitations ?? []).map((v, i) => <li key={i}>{v}</li>)}</ul></section>}
    {!!(message.evidence ?? []).length && <details><summary>Xem file và nguồn tham khảo</summary><ul>{(message.evidence ?? []).map(e => <li key={e.id}><Link to={`/app/projects/${project}?${new URLSearchParams({ section: 'explorer', mode: 'structure', commit: e.commit, path: e.path, scope: e.path.includes('/') ? e.path.slice(0, e.path.lastIndexOf('/')) : '' })}`}>{e.path}</Link> · dòng {e.line_start}–{e.line_end}</li>)}</ul><p>Đây là phần đọc mã và đề xuất; chưa chạy kiểm thử thay đổi.</p></details>}
  </div>
}

function Widget({ verified }: { verified: boolean }) {
  const location = useLocation(), routeProject = location.pathname.match(/\/projects\/([^/]+)/)?.[1] ?? ''
  const [narrow, setNarrow] = useState(() => matchMedia('(max-width:1279px)').matches)
  const [open, setOpen] = useState(false), [full, setFull] = useState(false), [width, setWidth] = useState(50)
  const [projects, setProjects] = useState<Project[]>([]), [project, setProject] = useState(routeProject)
  const [filter, setFilter] = useState(''), [question, setQuestion] = useState(''), [messages, setMessages] = useState<Message[]>([])
  const [context, setContext] = useState<Context | null>(null), [thread, setThread] = useState<Thread | null>(null)
  const [busy, setBusy] = useState(false), [status, setStatus] = useState(''), [error, setError] = useState('')
  const [quickHelpId, setQuickHelpId] = useState<string | null>(null)
  const [preview, setPreview] = useState<Preview | null>(null), [consentOpen, setConsentOpen] = useState(false)
  const [source, setSource] = useState(true), [agreed, setAgreed] = useState(false), [history, setHistory] = useState<Thread[] | null>(null)
  const consentDialog = useRef<HTMLDialogElement>(null)
  const launcher = useRef<HTMLButtonElement>(null), panel = useRef<HTMLElement>(null), transcript = useRef<HTMLDivElement>(null), input = useRef<HTMLTextAreaElement>(null)
  const epoch = useRef(0), flight = useRef<number | null>(null), alive = useRef(true), requestKey = useRef<{ question: string; key: string } | null>(null)
  const base = `/projects/${project}/assistant/v2`, selected = projects.find(p => p.id === project)
  const ready = verified && !!selected && !selected.archived && !selected.deleted
  const wasOpen = useRef(false)
  useEffect(() => {
    if (open) panel.current?.querySelector<HTMLButtonElement>('[aria-label="Đóng trợ lý"]')?.focus()
    else if (wasOpen.current) launcher.current?.focus()
    wasOpen.current = open
  }, [open])
  const modal = full || narrow
  useEffect(() => { alive.current = true; return () => { alive.current = false } }, [])
  useEffect(() => { const media = matchMedia('(max-width:1279px)'); const update = () => setNarrow(media.matches); media.addEventListener('change', update); return () => media.removeEventListener('change', update) }, [])
  useEffect(() => { if (!consentOpen) return; const previous = document.activeElement as HTMLElement | null; const dialog = consentDialog.current; dialog?.showModal(); return () => { dialog?.close(); previous?.focus() } }, [consentOpen])

  useEffect(() => {
    document.documentElement.classList.toggle('project-chat-open', open)
    document.documentElement.classList.toggle('project-chat-full', open && full)
    document.documentElement.style.setProperty('--project-chat-width', `${width}%`)
    return () => { document.documentElement.classList.remove('project-chat-open', 'project-chat-full') }
  }, [open, full, width])
  useEffect(() => {
    if (!open || !verified) return
    let live = true
    async function load() {
      const items = new Map<string, Project>()
      for (const archived of [false, true]) {
        let cursor: string | null | undefined
        do { const values = new URLSearchParams({ archived: String(archived) }); if (cursor) values.set('cursor', cursor); const page = await productRequest<components['schemas']['ProjectPage']>(`/projects?${values}`); for (const value of page.items) { if (value.access_role !== 'member') items.set(value.id, value) } cursor = page.next_cursor } while (cursor && live)
        if (!live) return
      }
      if (live) setProjects([...items.values()])
    }
    void load().catch(cause => { if (live) setError(failure(cause)) })
    return () => { live = false }
  }, [open, verified])
  useEffect(() => { transcript.current?.scrollTo({ top: transcript.current.scrollHeight }) }, [messages, status])
  useEffect(() => {
    if (!open || !modal) return
    const shell = document.querySelector<HTMLElement>('.workspace-shell'), previous = shell?.inert ?? false
    if (shell) shell.inert = true
    return () => { if (shell) shell.inert = previous }
  }, [open, modal])
  function choose(id: string) {
    epoch.current++; flight.current = null; setBusy(false); setProject(id); setThread(null); setContext(null); setPreview(null); setMessages([]); setError(''); setQuestion(''); setHistory(null); setConsentOpen(false); setStatus(''); requestKey.current = null
  }
  useEffect(() => {
    const handler = (event: Event) => { const id = (event as CustomEvent<string>).detail; if (id) choose(id); setOpen(true) }
    window.addEventListener('sr:open-chat', handler)
    return () => window.removeEventListener('sr:open-chat', handler)
  }, [])
  function close() { setOpen(false); setFull(false); launcher.current?.focus() }
  async function getContext(forceLatest = false) {
    const started = epoch.current
    const check = () => { if (!alive.current || started !== epoch.current) throw new Error('Dự án đã thay đổi.') }
    let value = await productRequest<Context>(base+'/context'+(thread && !forceLatest ? '?commit='+thread.commit : ''))
    if (!value.ready || forceLatest) {
      const sha = forceLatest ? value.latest_commit : value.commit
      let job = value.job_id && !forceLatest ? await productRequest<components['schemas']['SystemJob']>(`/projects/${project}/architecture/system/jobs/${value.job_id}`) : null
      if (!job || !['queued', 'running'].includes(job.status)) job = await productRequest<components['schemas']['SystemJob']>(base+'/prepare', 'POST', { ...(sha ? { commit: sha } : {}), idempotency_key: 'chat-read-'+(sha ?? crypto.randomUUID()) })
      for (let count = 0; count < 200 && ['queued', 'running'].includes(job.status); count++) {
        check(); setStatus(job.total ? `Đang đọc dự án: ${job.processed}/${job.total} file. Bạn có thể quay lại sau.` : 'Đang đọc dự án để trả lời bạn…')
        await new Promise(resolve => setTimeout(resolve, 1500))
        if (!alive.current) throw new Error('Đã đóng phiên làm việc.')
        job = await productRequest<components['schemas']['SystemJob']>(`/projects/${project}/architecture/system/jobs/${job.id}`)
      }
      if (!['completed', 'partial'].includes(job.status)) throw new Error('Chưa đọc xong dự án. Dữ liệu đã đọc được giữ lại; hãy tiếp tục tại Kiến trúc.')
      value = await productRequest<Context>(base+'/context?commit='+job.commit)
    }
    check(); setContext(value); return value
  }
  async function ask(event?: React.FormEvent) {
    event?.preventDefault()
    if (flight.current !== null || !question.trim() || !ready || thread?.legacy) return
    flight.current = epoch.current; setBusy(true); setError('')
    const current = epoch.current, active = () => alive.current && epoch.current === current
    try {
      setStatus('Đang tìm thông tin trong dự án…')
      const data = await getContext()
      if (!active()) return
      if (!data.commit || !data.ready) throw new Error('Chưa đủ dữ liệu để trả lời. Hãy đọc dự án trước.')
      const permission = await productRequest<Preview>(base+'/consent-preview', 'POST', { commit: data.commit, idempotency_key: crypto.randomUUID() })
      if (!active()) return
      setPreview(permission)
      if (!permission.consent_id) { setSource(true); setAgreed(false); setConsentOpen(true); return }
      const currentThread = thread ?? await productRequest<Thread>(base+'/threads', 'POST', { commit: data.commit, idempotency_key: crypto.randomUUID() })
      if (!active()) return
      setThread(currentThread)
      const outgoing = JSON.stringify({ question: question.trim(), consent: permission.consent_id, thread: currentThread.id })
      if (requestKey.current?.question !== outgoing) requestKey.current = { question: outgoing, key: crypto.randomUUID() }
      let message = await productRequest<Message>(`${base}/threads/${currentThread.id}/messages`, 'POST', { question: question.trim(), consent_id: permission.consent_id, idempotency_key: requestKey.current.key })
      if (!active()) return
      setMessages(old => [...old.filter(m => m.id !== message.id), message])
      for (let count = 0; count < 100 && ['queued', 'running'].includes(message.status); count++) {
        setStatus('Trợ lý đang chuẩn bị câu trả lời…')
        await new Promise(resolve => setTimeout(resolve, 1500))
        if (!active()) return
        const values = await productRequest<Message[]>(`${base}/threads/${currentThread.id}/messages`)
        if (!active()) return
        const latest = values.find(m => m.id === message.id)
        if (!latest) throw new Error('Cuộc trò chuyện chưa mở được. Hãy kiểm tra Lịch sử.')
        message = latest; setMessages(values)
      }
      if (message.status === 'completed') { setQuestion(''); requestKey.current = null; input.current?.focus() }
      else if (message.status === 'failed') { requestKey.current = null; setError(errors[message.error_code ?? ''] ?? 'Chưa thể trả lời câu hỏi này. Bạn có thể thử hỏi cụ thể hơn.') }
      else setError('Câu hỏi vẫn đang xử lý. Bạn có thể xem lại trong Lịch sử; không cần gửi lại.')
    } catch (cause) { if (active()) setError(failure(cause)) }
    finally { if (flight.current === current) flight.current = null; if (active()) { setBusy(false); setStatus('') } }
  }
  async function grant() {
    if (!preview || !agreed) return
    const current = epoch.current
    setBusy(true); setError('')
    try { const value = await productRequest<Preview>(base+'/consents', 'POST', { commit: preview.commit, context_hash: preview.context_hash, allow_metadata: true, allow_source: source }); if (alive.current && current === epoch.current) { setPreview(value); setConsentOpen(false) } }
    catch (cause) { if (alive.current && current === epoch.current) setError(failure(cause)) }
    finally { if (alive.current && current === epoch.current) { setBusy(false); input.current?.focus() } }
  }
  async function menuAction(action: 'history' | 'privacy' | 'latest' | 'revoke') {
    const current = epoch.current, active = () => alive.current && current === epoch.current
    setBusy(true); setError('')
    panel.current?.querySelector<HTMLDetailsElement>('.chat-menu')?.removeAttribute('open')
    try {
      if (action === 'history') {
        const values = await productRequest<Thread[]>(base+'/threads')
        if (active()) setHistory(values)
      } else if (action === 'privacy') {
        const data = await getContext()
        if (!active()) return
        const value = await productRequest<Preview>(base+'/consent-preview', 'POST', { commit: data.commit, idempotency_key: crypto.randomUUID() })
        if (active()) { setPreview(value); setSource(value.allow_source ?? true); setAgreed(false); setConsentOpen(true) }
      } else if (action === 'revoke' && preview?.consent_id) {
        await productRequest(base+'/consents/'+preview.consent_id, 'DELETE')
        if (active()) { setPreview(null); setConsentOpen(false) }
      } else if (action === 'latest') {
        setThread(null); setMessages([]); setHistory(null); requestKey.current = null
        await getContext(true)
      }
    } catch (cause) { if (active()) setError(failure(cause)) }
    finally { if (active()) { setBusy(false); setStatus('') } }
  }
  async function openThread(value: Thread) {
    const current = ++epoch.current; setThread(value); setHistory(null); setError(''); setBusy(true)
    try {
      if (value.legacy) {
        const old = await productRequest<components['schemas']['AssistantMessage'][]>(`/projects/${project}/assistant/threads/${value.id}/messages`)
        if (!alive.current || current !== epoch.current) return
        setMessages(old.map(m => ({ id: m.id, question: m.question, status: 'completed', answer: { schema_version: '2.0.0', summary: m.ai?.result?.data?.summary ?? m.reply.summary, changes: [], flow: [], next_steps: [], limitations: m.reply.limitations }, evidence: [], created_at: m.created_at, technical: {} })))
      } else { const values = await productRequest<Message[]>(`${base}/threads/${value.id}/messages`); if (!alive.current || current !== epoch.current) return; setMessages(values) }
      const data = await productRequest<Context>(base+'/context?commit='+value.commit); if (alive.current && current === epoch.current) setContext(data)
    } catch (cause) { if (alive.current && current === epoch.current) setError(failure(cause)) }
    finally { if (alive.current && current === epoch.current) setBusy(false) }
  }
  const activeQuickHelp = quickHelpTopics.find(item => item.id === quickHelpId) ?? null
  return <div className="project-chat-root"><button ref={launcher} className="chatbot-launcher" aria-expanded={open} aria-controls="project-chat" onClick={() => { if (open) close(); else { if (routeProject && project !== routeProject) choose(routeProject); setOpen(true) } }}>✦ Hỏi trợ lý</button>
    {open && <aside ref={panel} id="project-chat" className={`project-chat${full ? ' is-full' : ''}`} role={modal ? 'dialog' : 'complementary'} aria-modal={modal || undefined} aria-label="Trợ lý dự án" onKeyDown={e => {
      if (e.key === 'Escape' && !consentOpen) { e.stopPropagation(); close() }
      if (modal && !consentOpen && e.key === 'Tab') { const nodes = panel.current?.querySelectorAll<HTMLElement>('button:not(:disabled),textarea:not(:disabled),input:not(:disabled),select:not(:disabled),a[href],summary'); const first = nodes?.[0], last = nodes?.[nodes.length-1]; if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last?.focus() } else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first?.focus() } }
    }}>
      <header><h2>Trợ lý dự án</h2><div><details className="chat-menu"><summary aria-label="Tùy chọn trò chuyện">•••</summary><div><button disabled={busy} onClick={() => { epoch.current++; flight.current=null; setThread(null); setMessages([]); setContext(null); setHistory(null); setQuestion(''); setError(''); requestKey.current=null; panel.current?.querySelector<HTMLDetailsElement>('.chat-menu')?.removeAttribute('open') }}>Cuộc trò chuyện mới</button><button disabled={!project || busy} onClick={() => void menuAction('history')}>Lịch sử</button><button disabled={!project || busy} onClick={() => void menuAction('privacy')}>Quyền sử dụng dữ liệu</button><label>Chiều rộng<input type="range" min="40" max="65" value={width} onChange={e => setWidth(Number(e.target.value))} /></label></div></details><button aria-label={full ? 'Thu nhỏ trợ lý' : 'Mở toàn màn hình'} onClick={() => setFull(v => !v)}>{full ? '↙' : '⛶'}</button><button aria-label="Đóng trợ lý" onClick={close}>×</button></div></header>
      <div className="chat-project"><label htmlFor="chat-project">Dự án</label><select id="chat-project" disabled={busy} value={project} onChange={e => choose(e.target.value)}><option value="">Chọn dự án</option>{projects.filter(p => p.id === project || !filter || p.title.toLocaleLowerCase().includes(filter.toLocaleLowerCase())).map(p => <option key={p.id} value={p.id}>{p.title}{p.archived ? ' (đã lưu trữ)' : ''}</option>)}</select>{projects.length > 10 && <input aria-label="Tìm dự án" placeholder="Tìm dự án…" value={filter} onChange={e => setFilter(e.target.value)} />}</div>
      <div className="chat-transcript" ref={transcript} aria-live="polite">{!messages.length && !history && <><p className="chat-empty">{verified ? 'Chọn dự án, rồi hỏi điều bạn muốn hiểu hoặc thay đổi.' : 'Đăng nhập và xác thực email để hỏi về dự án của bạn.'}</p>
        <div className="chat-quick-help" aria-label="Hỏi nhanh cách dùng SmartRegression">
          <span className="chat-quick-title">Giải thích nhanh (không cần gọi AI)</span>
          <div className="chat-quick-pills">{quickHelpTopics.map(item => <button type="button" key={item.id} aria-pressed={quickHelpId === item.id} onClick={() => setQuickHelpId(current => current === item.id ? null : item.id)}>{item.label}</button>)}</div>
          {activeQuickHelp && <div className="chat-help-card" role="region" aria-label={activeQuickHelp.title}><div className="chat-help-card-head"><strong>{activeQuickHelp.title}</strong><button type="button" className="chat-help-close" onClick={() => setQuickHelpId(null)}>Ẩn</button></div><p>{activeQuickHelp.text}</p></div>}
        </div></>}
        {history && <section><h3>Cuộc trò chuyện đã lưu</h3>{history.length ? history.map(t => <button className="chat-history-item" key={t.id} onClick={() => void openThread(t)}>{t.title}<small>{new Date(t.created_at).toLocaleString('vi-VN')}{t.legacy ? ' · Bản cũ' : ''}</small></button>) : <p>Chưa có cuộc trò chuyện nào.</p>}<button onClick={() => setHistory(null)}>Quay lại</button></section>}
        {context?.latest_commit && thread && context.latest_commit !== thread.commit && <p className="chat-version-note">Dự án có phiên bản mới. Cuộc trò chuyện này giữ dữ liệu đã đọc.<button disabled={busy} onClick={() => void menuAction('latest')}>Đọc bản mới</button></p>}
        {thread?.legacy && <p>Đây là hội thoại cũ, bạn vẫn đọc lại được. Chọn “Cuộc trò chuyện mới” để hỏi tiếp bằng dữ liệu hiện tại.</p>}
        {messages.map(m => <article key={m.id} className="chat-turn"><div className="chat-question"><strong>Bạn</strong><p>{m.question}</p></div><div className="chat-response"><strong>Trợ lý</strong>{m.answer ? <AnswerView value={m.answer} message={m} project={project} /> : m.status === 'failed' ? <p className="chat-failed">{errors[m.error_code ?? ''] ?? 'Chưa thể trả lời câu hỏi này.'}</p> : <p>Đang chuẩn bị câu trả lời…</p>}</div></article>)}
      </div>
      <footer>{error && <FormNotice error>{error}</FormNotice>}{status && <p role="status">{status}</p>}<form onSubmit={e => void ask(e)}><label className="sr-only" htmlFor="chat-question">Câu hỏi về dự án</label><textarea ref={input} id="chat-question" value={question} onChange={e => { setQuestion(e.target.value); requestKey.current=null }} placeholder="Bạn muốn tìm hiểu hoặc thay đổi điều gì?" maxLength={2000} disabled={!ready || busy || !!thread?.legacy} onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); void ask() } }} /><button className="primary-button" disabled={!ready || busy || !question.trim() || !!thread?.legacy}>Gửi</button></form></footer>
      {consentOpen && preview && <dialog ref={consentDialog} className="chat-permission" aria-labelledby="chat-permission-title" onCancel={e => { e.preventDefault(); setConsentOpen(false) }}><h3 id="chat-permission-title">Cho phép trợ lý đọc dữ liệu dự án?</h3><p>Câu hỏi và thông tin dự án được gửi tới {preview.provider} để chuẩn bị câu trả lời. Bạn duyệt một lần cho phiên bản này và có thể thu hồi bất cứ lúc nào.</p><label><input type="checkbox" checked={source} onChange={e => setSource(e.target.checked)} />Cho phép dùng trích đoạn mã liên quan để trả lời cụ thể hơn</label><details><summary>Xem {preview.files.length} file trong phạm vi được phép</summary><ul>{preview.files.map(p => <li key={p}>{p}</li>)}</ul><p>{preview.limits}</p></details><label><input type="checkbox" checked={agreed} onChange={e => setAgreed(e.target.checked)} />Tôi đồng ý sử dụng dữ liệu trong phạm vi trên</label>{error && <FormNotice error>{error}</FormNotice>}<div><button disabled={busy} onClick={() => setConsentOpen(false)}>Để sau</button>{preview.consent_id && <button disabled={busy} onClick={() => void menuAction('revoke')}>Thu hồi quyền</button>}<button className="primary-button" disabled={busy || !agreed} onClick={() => void grant()}>Đồng ý</button></div><p>Sau khi đồng ý, bấm Gửi để tiếp tục câu hỏi.</p></dialog>}
    </aside>}
  </div>
}

export function Chatbot() {
  const { state } = useAuth()
  return <Widget key={state.kind === 'user' ? state.user.id : 'guest'} verified={state.kind === 'user' && state.user.verified} />
}
