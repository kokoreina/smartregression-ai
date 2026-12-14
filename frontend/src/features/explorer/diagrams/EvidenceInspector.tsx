import { useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import type { components } from '../../../types/generated'
import './evidenceInspector.css'

type Document = components['schemas']['SystemDocument']
type ComponentItem = Document['components'][number]
type RelationshipItem = Document['relationships'][number]
type EvidenceItem = Document['evidence'][number]
type Source = components['schemas']['SourceRange']

type AccentTone = 'indigo' | 'emerald' | 'sky' | 'amber'

const LANGUAGE_BY_EXT: Record<string, string> = {
  py: 'Python',
  ts: 'TypeScript',
  tsx: 'TSX',
  js: 'JavaScript',
  jsx: 'JSX',
  mjs: 'JavaScript',
  cjs: 'JavaScript',
  java: 'Java',
  kt: 'Kotlin',
  go: 'Go',
  rs: 'Rust',
  rb: 'Ruby',
  php: 'PHP',
  cs: 'C#',
  yml: 'YAML',
  yaml: 'YAML',
  json: 'JSON',
  toml: 'TOML',
  tf: 'Terraform',
  hcl: 'HCL',
  sql: 'SQL',
  sh: 'Shell',
  ps1: 'PowerShell',
  md: 'Markdown',
  html: 'HTML',
  css: 'CSS',
  xml: 'XML',
}

const KEYWORDS = new Set([
  'with', 'as', 'def', 'async', 'await', 'return', 'if', 'else', 'elif', 'not',
  'and', 'or', 'raise', 'class', 'for', 'in', 'from', 'import', 'export', 'default',
  'const', 'let', 'var', 'function', 'try', 'catch', 'finally', 'throw', 'new',
  'public', 'private', 'protected', 'static', 'void', 'interface', 'type', 'extends',
  'implements', 'package', 'true', 'false', 'null', 'None', 'True', 'False', 'yield',
])

const SQL_WORDS_RE = /\b(SELECT|FROM|WHERE|INSERT|INTO|UPDATE|DELETE|CREATE|ALTER|DROP|TABLE|EXTENSION|INDEX|ROLE|SET|VALUES|JOIN|LEFT|RIGHT|INNER|ON|GROUP|ORDER|BY|LIMIT|AND|OR|NOT|EXISTS|IF|CHECKPOINT)\b/g

function detectLanguage(path: string): string {
  const name = path.split('/').pop() ?? path
  if (name.toLowerCase().startsWith('dockerfile')) return 'Docker'
  if (name.toLowerCase() === 'caddyfile') return 'Caddy'
  const dot = name.lastIndexOf('.')
  if (dot < 0) return 'Text'
  return LANGUAGE_BY_EXT[name.slice(dot + 1).toLowerCase()] ?? 'Text'
}

function splitPath(path: string): { file: string; dir: string } {
  const idx = path.lastIndexOf('/')
  if (idx < 0) return { file: path, dir: './' }
  return { file: path.slice(idx + 1), dir: path.slice(0, idx + 1) }
}

function safeGitHubBlobUrl(repoUrl: string, commit: string, path: string, start?: number | null, end?: number | null): string | null {
  try {
    const parsed = new URL(repoUrl)
    if (parsed.protocol !== 'https:' || parsed.hostname !== 'github.com') return null
    const cleanRepo = parsed.pathname.replace(/\.git$/, '').replace(/\/+$/, '')
    const encodedPath = path.split('/').map(encodeURIComponent).join('/')
    const anchor = start ? (end && end > start ? `#L${start}-L${end}` : `#L${start}`) : ''
    return `https://github.com${cleanRepo}/blob/${encodeURIComponent(commit)}/${encodedPath}${anchor}`
  } catch {
    return null
  }
}

function highlightStringInner(inner: string, keyPrefix: string): ReactNode[] {
  const nodes: ReactNode[] = []
  let last = 0
  let idx = 0
  SQL_WORDS_RE.lastIndex = 0
  let match: RegExpExecArray | null
  while ((match = SQL_WORDS_RE.exec(inner)) !== null) {
    if (match.index > last) nodes.push(inner.slice(last, match.index))
    nodes.push(<span key={`${keyPrefix}-sql-${idx++}`} className="sr-ei-tok-sql">{match[0]}</span>)
    last = match.index + match[0].length
  }
  if (last < inner.length) nodes.push(inner.slice(last))
  return nodes
}

const TOKEN_RE = /(#.*$|\/\/.*$)|("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')|(\b[A-Za-z_][A-Za-z0-9_]*)(?=\s*\()|(\b[A-Za-z_][A-Za-z0-9_]*)(?==(?!=))|(\b[A-Za-z_][A-Za-z0-9_]*\b)/g

function renderHighlightedLine(line: string, lineIndex: number): ReactNode {
  if (!line) return ' '
  const parts: ReactNode[] = []
  let last = 0
  let tokIdx = 0
  TOKEN_RE.lastIndex = 0
  let match: RegExpExecArray | null
  while ((match = TOKEN_RE.exec(line)) !== null) {
    if (match.index > last) parts.push(line.slice(last, match.index))
    const [full, comment, str, fnName, paramName, word] = match
    const key = `${lineIndex}-${tokIdx++}`
    if (comment) {
      parts.push(<span key={key} className="sr-ei-tok-comment">{comment}</span>)
    } else if (str) {
      parts.push(<span key={key} className="sr-ei-tok-str">{highlightStringInner(str, key)}</span>)
    } else if (fnName) {
      parts.push(
        <span key={key} className={KEYWORDS.has(fnName) ? 'sr-ei-tok-kw' : 'sr-ei-tok-fn'}>
          {fnName}
        </span>,
      )
    } else if (paramName) {
      parts.push(<span key={key} className="sr-ei-tok-param">{paramName}</span>)
    } else if (word && KEYWORDS.has(word)) {
      parts.push(<span key={key} className="sr-ei-tok-kw">{word}</span>)
    } else {
      parts.push(full)
    }
    last = match.index + full.length
  }
  if (last < line.length) parts.push(line.slice(last))
  return parts
}

function resolveAccent(node?: ComponentItem, edge?: RelationshipItem): { tone: AccentTone; tag: string; icon: ReactNode } {
  if (edge) {
    return {
      tone: 'emerald',
      tag: edge.protocol || 'Quan hệ',
      icon: (
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M5 12h14" />
          <path d="m13 6 6 6-6 6" />
        </svg>
      ),
    }
  }
  const cat = node?.category ?? 'backend'
  if (cat === 'database') {
    return {
      tone: 'indigo',
      tag: 'Database',
      icon: (
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <ellipse cx="12" cy="5" rx="9" ry="3" />
          <path d="M3 5v14a9 3 0 0 0 18 0V5" />
          <path d="M3 12a9 3 0 0 0 18 0" />
        </svg>
      ),
    }
  }
  if (cat === 'external' || cat === 'messaging' || cat === 'infrastructure') {
    return {
      tone: 'amber',
      tag: cat === 'messaging' ? 'Event Bus' : cat === 'infrastructure' ? 'Hạ tầng' : 'Dịch vụ ngoài',
      icon: (
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M12 3l2.4 6.6L21 12l-6.6 2.4L12 21l-2.4-6.6L3 12l6.6-2.4L12 3z" />
        </svg>
      ),
    }
  }
  if (cat === 'worker' || cat === 'pipeline' || cat === 'cli') {
    return {
      tone: 'sky',
      tag: cat === 'cli' ? 'CLI' : 'Worker',
      icon: (
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M12 2v4" />
          <path d="m16.2 7.8 2.9-2.9" />
          <path d="M18 12h4" />
          <path d="m16.2 16.2 2.9 2.9" />
          <path d="M12 18v4" />
          <path d="m4.9 19.1 2.9-2.9" />
          <path d="M2 12h4" />
          <path d="m4.9 4.9 2.9 2.9" />
        </svg>
      ),
    }
  }
  if (cat === 'frontend' || cat === 'mobile') {
    return {
      tone: 'sky',
      tag: cat === 'mobile' ? 'Mobile' : 'Frontend',
      icon: (
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <rect x="3" y="4" width="18" height="14" rx="2" />
          <path d="M8 20h8" />
          <path d="M12 18v2" />
        </svg>
      ),
    }
  }
  return {
    tone: 'emerald',
    tag: node?.technology || 'Service',
    icon: (
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
        <rect x="2" y="3" width="20" height="7" rx="2" />
        <rect x="2" y="14" width="20" height="7" rx="2" />
        <line x1="6" y1="6.5" x2="6.01" y2="6.5" />
        <line x1="6" y1="17.5" x2="6.01" y2="17.5" />
      </svg>
    ),
  }
}

export function EvidenceInspector({
  doc,
  node,
  edge,
  proofs,
  activeProofId,
  source,
  outgoing,
  incoming,
  onSelectProof,
  onSelectTarget,
  onClose,
}: {
  doc: Document
  node?: ComponentItem
  edge?: RelationshipItem
  proofs: EvidenceItem[]
  activeProofId: string
  source: Source | null
  outgoing: RelationshipItem[]
  incoming: RelationshipItem[]
  onSelectProof: (proof: EvidenceItem) => void
  onSelectTarget: (id: string, focusOpts: { nodeId?: string; edgeId?: string; fromId?: string; toId?: string }) => void
  onClose: () => void
}) {
  const [pathsOpen, setPathsOpen] = useState(false)
  const [copied, setCopied] = useState(false)
  const [barStyle, setBarStyle] = useState<{ top: number; height: number; visible: boolean }>({
    top: 6,
    height: 36,
    visible: false,
  })
  const listRef = useRef<HTMLDivElement | null>(null)
  const codeScrollRef = useRef<HTMLDivElement | null>(null)

  const activeProof = useMemo(
    () => proofs.find(p => p.id === activeProofId) ?? proofs[0] ?? null,
    [proofs, activeProofId],
  )
  const activeIdx = activeProof ? proofs.findIndex(p => p.id === activeProof.id) : -1
  const accent = resolveAccent(node, edge)

  const basisText = node
    ? node.basis === 'source'
      ? 'Tìm thấy trong mã'
      : node.basis === 'configuration'
        ? 'Khai báo trong cấu hình'
        : 'Mô tả trong tài liệu'
    : edge?.protocol
      ? `Giao thức ${edge.protocol}`
      : 'Quan hệ có bằng chứng'

  const subtitle = `${basisText} · ${proofs.length} bằng chứng`
  const title = node?.label ?? edge?.label ?? 'Chi tiết'
  const footerSummary = node?.role || edge?.condition || (edge?.protocol ? `Giao thức: ${edge.protocol}` : '')

  const updateActiveBar = () => {
    const listEl = listRef.current
    if (!listEl || activeIdx < 0) {
      setBarStyle(prev => (prev.visible ? { ...prev, visible: false } : prev))
      return
    }
    const row = listEl.querySelector<HTMLElement>(`[data-ei-idx="${activeIdx}"]`)
    if (!row) return
    const nextTop = row.offsetTop - listEl.scrollTop + 6
    const nextHeight = Math.max(24, row.offsetHeight - 12)
    setBarStyle({ top: nextTop, height: nextHeight, visible: true })
  }

  useLayoutEffect(() => {
    updateActiveBar()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeIdx, proofs.length, pathsOpen, node?.id, edge?.id])

  useEffect(() => {
    if (codeScrollRef.current) {
      codeScrollRef.current.scrollTop = 0
      codeScrollRef.current.scrollLeft = 0
    }
  }, [source?.path, source?.line_start])

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null
      if (target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName)) return
      if (event.key === 'Escape') {
        onClose()
      } else if ((event.key === 'ArrowDown' || event.key === 'ArrowUp') && proofs.length > 1) {
        event.preventDefault()
        const cur = activeIdx >= 0 ? activeIdx : 0
        const nextIdx =
          event.key === 'ArrowDown'
            ? (cur + 1) % proofs.length
            : (cur - 1 + proofs.length) % proofs.length
        const nextProof = proofs[nextIdx]
        if (nextProof) onSelectProof(nextProof)
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [activeIdx, onClose, onSelectProof, proofs])

  async function handleCopy() {
    if (!source?.content) return
    try {
      await navigator.clipboard.writeText(source.content)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1500)
    } catch {
      // Fallback ignored if clipboard blocked
    }
  }

  function openExternalSource(proof: EvidenceItem | null) {
    if (!proof) return
    const url = safeGitHubBlobUrl(doc.repository_url, doc.commit, proof.path, proof.line_start, proof.line_end)
    if (url) {
      window.open(url, '_blank', 'noopener,noreferrer')
    } else {
      onSelectProof(proof)
    }
  }

  const totalLinks = incoming.length + outgoing.length
  const codeLines = source ? source.content.replace(/\r\n/g, '\n').split('\n') : []
  const codeStartLine = source?.line_start ?? activeProof?.line_start ?? 1
  const matchStart = activeProof?.line_start ?? -1
  const matchEnd = activeProof?.line_end ?? matchStart
  const activeUrl = activeProof
    ? safeGitHubBlobUrl(doc.repository_url, doc.commit, activeProof.path, activeProof.line_start, activeProof.line_end)
    : null

  return (
    <aside className="sr-ei-shell" aria-label={`Chi tiết ${title}`}>
      {/* A) STICKY HEADER */}
      <div className="sr-ei-header">
        <div className="sr-ei-head-left">
          <div className={`sr-ei-icon-badge is-${accent.tone}`}>{accent.icon}</div>
          <div className="sr-ei-head-meta">
            <div className="sr-ei-title-row">
              <h3 className="sr-ei-title" title={title}>{title}</h3>
              <span className={`sr-ei-type-tag is-${accent.tone}`}>{accent.tag}</span>
            </div>
            <div className="sr-ei-subtitle">
              <span className="sr-ei-dot" aria-hidden="true" />
              <span>{subtitle}</span>
            </div>
          </div>
        </div>
        <button
          type="button"
          className="sr-ei-close-btn"
          title="Đóng chi tiết (Esc)"
          aria-label="Đóng chi tiết"
          onClick={onClose}
        >
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M18 6 6 18M6 6l12 12" />
          </svg>
        </button>
      </div>

      {/* B) COLLAPSIBLE PATHS / ENDPOINTS STRIP */}
      {edge && (
        <div className="sr-ei-edge-strip">
          <button
            type="button"
            className="sr-ei-path-pill"
            onClick={() => onSelectTarget(edge.source, { nodeId: edge.source })}
          >
            <span>Từ: {doc.components.find(c => c.id === edge.source)?.label ?? edge.source}</span>
          </button>
          <span className="sr-ei-edge-arrow" aria-hidden="true">→</span>
          <button
            type="button"
            className="sr-ei-path-pill"
            onClick={() => onSelectTarget(edge.target, { nodeId: edge.target })}
          >
            <span>Đến: {doc.components.find(c => c.id === edge.target)?.label ?? edge.target}</span>
          </button>
        </div>
      )}

      {node && totalLinks > 0 && (
        <div className="sr-ei-paths-strip">
          <button
            type="button"
            className="sr-ei-paths-toggle"
            aria-expanded={pathsOpen}
            onClick={() => setPathsOpen(open => !open)}
          >
            <span className="sr-ei-paths-toggle-left">
              <svg
                className={`sr-ei-chevron${pathsOpen ? ' is-open' : ''}`}
                width="14"
                height="14"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <path d="m9 18 6-6-6-6" />
              </svg>
              <span>
                {totalLinks} kết nối ({incoming.length} đi vào · {outgoing.length} đi ra)
              </span>
            </span>
            <span className="sr-ei-paths-tag">IN / OUT</span>
          </button>
          <div className={`sr-ei-accordion${pathsOpen ? ' is-open' : ''}`}>
            <div className="sr-ei-accordion-inner">
              <div className="sr-ei-paths-pills">
                {incoming.map(rel => (
                  <button
                    key={rel.id}
                    type="button"
                    className="sr-ei-path-pill"
                    title={rel.label}
                    onClick={() =>
                      onSelectTarget(rel.id, { edgeId: rel.id, fromId: rel.source, toId: rel.target })
                    }
                  >
                    ← {doc.components.find(c => c.id === rel.source)?.label ?? rel.source}
                  </button>
                ))}
                {outgoing.map(rel => (
                  <button
                    key={rel.id}
                    type="button"
                    className="sr-ei-path-pill is-out"
                    title={rel.label}
                    onClick={() =>
                      onSelectTarget(rel.id, { edgeId: rel.id, fromId: rel.source, toId: rel.target })
                    }
                  >
                    → {doc.components.find(c => c.id === rel.target)?.label ?? rel.target}
                  </button>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* PANEL BODY: MASTER-DETAIL EVIDENCE LIST + MINI CODE VIEWER */}
      <div className="sr-ei-body" key={node?.id ?? edge?.id ?? 'empty'}>
        {edge && (edge.interactions?.length ?? 0) > 0 && (
          <div className="sr-ei-interactions-section">
            <div className="sr-ei-section-bar">
              <span className="sr-ei-section-title">
                DỮ LIỆU TRAO ĐỔI TĨNH ({edge.interactions!.length})
              </span>
            </div>
            <ul className="sr-ei-interaction-list">
              {edge.interactions!.map((ix, idx) => {
                const ghUrl = ix.source_path
                  ? safeGitHubBlobUrl(doc.repository_url, doc.commit, ix.source_path, ix.line, ix.line)
                  : null
                return (
                  <li key={`${ix.operation}-${ix.target}-${idx}`} className="sr-ei-interaction-item">
                    <div className="sr-ei-interaction-top">
                      <span className="sr-ei-op-badge">{ix.operation}</span>
                      {ghUrl && (
                        <a
                          href={ghUrl}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="sr-ei-ix-gh"
                          title="Mở dòng mã nguồn trên GitHub"
                        >
                          Mở nguồn ↗
                        </a>
                      )}
                    </div>
                    <p className="sr-ei-interaction-summary">{ix.summary}</p>
                  </li>
                )
              })}
            </ul>
          </div>
        )}

        {node && (node.exposed_endpoints?.length ?? 0) > 0 && (
          <div className="sr-ei-interactions-section">
            <div className="sr-ei-section-bar">
              <span className="sr-ei-section-title">
                API CỦA {node.label.toUpperCase()} ({node.exposed_endpoints!.length})
              </span>
            </div>
            <p className="sr-ei-section-hint">
              Endpoint service này mở ra để client hoặc service khác gọi vào.
            </p>
            <ul className="sr-ei-endpoint-list">
              {node.exposed_endpoints!.map(ep => (
                <li key={ep} className="sr-ei-endpoint-item">
                  <code>{ep}</code>
                </li>
              ))}
            </ul>
          </div>
        )}

        {node && (outgoing.some(r => (r.interactions?.length ?? 0) > 0) || incoming.some(r => (r.interactions?.length ?? 0) > 0)) && (
          <div className="sr-ei-interactions-section">
            <div className="sr-ei-section-bar">
              <span className="sr-ei-section-title">LUỒNG TRAO ĐỔI DỮ LIỆU ĐẦY ĐỦ</span>
            </div>
            <ul className="sr-ei-interaction-list">
              {outgoing
                .filter(rel => (rel.interactions?.length ?? 0) > 0)
                .flatMap(rel => {
                  const peer = doc.components.find(c => c.id === rel.target)?.label ?? rel.target
                  return (rel.interactions ?? []).map((ix, idx) => {
                    const ghUrl = ix.source_path
                      ? safeGitHubBlobUrl(doc.repository_url, doc.commit, ix.source_path, ix.line, ix.line)
                      : null
                    return (
                      <li key={`out-${rel.id}-${idx}`} className="sr-ei-interaction-item">
                        <div className="sr-ei-interaction-top">
                          <span className="sr-ei-flow-peer">→ {peer}</span>
                          {ghUrl && (
                            <a href={ghUrl} target="_blank" rel="noopener noreferrer" className="sr-ei-ix-gh">
                              Mở nguồn ↗
                            </a>
                          )}
                        </div>
                        <p className="sr-ei-interaction-summary">{ix.summary}</p>
                      </li>
                    )
                  })
                })}
              {incoming
                .filter(rel => (rel.interactions?.length ?? 0) > 0)
                .flatMap(rel => {
                  const peer = doc.components.find(c => c.id === rel.source)?.label ?? rel.source
                  return (rel.interactions ?? []).map((ix, idx) => {
                    const ghUrl = ix.source_path
                      ? safeGitHubBlobUrl(doc.repository_url, doc.commit, ix.source_path, ix.line, ix.line)
                      : null
                    return (
                      <li key={`in-${rel.id}-${idx}`} className="sr-ei-interaction-item">
                        <div className="sr-ei-interaction-top">
                          <span className="sr-ei-flow-peer is-in">← {peer}</span>
                          {ghUrl && (
                            <a href={ghUrl} target="_blank" rel="noopener noreferrer" className="sr-ei-ix-gh">
                              Mở nguồn ↗
                            </a>
                          )}
                        </div>
                        <p className="sr-ei-interaction-summary">{ix.summary}</p>
                      </li>
                    )
                  })
                })}
            </ul>
          </div>
        )}

        {/* C) EVIDENCE LIST */}
        <div className="sr-ei-list-section">
          <div className="sr-ei-section-bar">
            <span className="sr-ei-section-title">BẰNG CHỨNG MÃ NGUỒN ({proofs.length})</span>
            {proofs.length > 1 && <span className="sr-ei-kbd-hint">↑ ↓ chuyển file</span>}
          </div>

          <div className="sr-ei-list-box">
            {barStyle.visible && (
              <div
                className="sr-ei-active-bar"
                style={{
                  height: `${barStyle.height}px`,
                  transform: `translateY(${barStyle.top}px)`,
                }}
                aria-hidden="true"
              />
            )}
            <div
              ref={listRef}
              className="sr-ei-list sr-ei-slim-scroll"
              onScroll={updateActiveBar}
            >
              {proofs.length === 0 && (
                <div className="sr-ei-empty">Chưa có trích dẫn tệp nguồn cho mục này.</div>
              )}
              {proofs.map((proof, idx) => {
                const isActive = activeProof?.id === proof.id
                const { file, dir } = splitPath(proof.path)
                const rangeLabel =
                  proof.line_start != null
                    ? proof.line_end && proof.line_end !== proof.line_start
                      ? `L${proof.line_start}–${proof.line_end}`
                      : `L${proof.line_start}`
                    : 'File'
                return (
                  <div
                    key={proof.id}
                    data-ei-idx={idx}
                    role="button"
                    tabIndex={0}
                    className={`sr-ei-row${isActive ? ' is-active' : ''}`}
                    onClick={() => onSelectProof(proof)}
                    onKeyDown={e => {
                      if (e.key === 'Enter' || e.key === ' ') {
                        e.preventDefault()
                        onSelectProof(proof)
                      }
                    }}
                  >
                    <div className="sr-ei-row-left">
                      <svg className="sr-ei-file-ico" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                        <path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z" />
                        <polyline points="14 2 14 8 20 8" />
                      </svg>
                      <div className="sr-ei-row-text">
                        <div className="sr-ei-row-file" title={proof.path}>{file}</div>
                        <div className="sr-ei-row-dir" title={proof.path}>{dir}</div>
                      </div>
                    </div>
                    <div className="sr-ei-row-right">
                      <span className={`sr-ei-range-pill${isActive ? ' is-active' : ''}`}>{rangeLabel}</span>
                      <button
                        type="button"
                        className="sr-ei-ext-btn"
                        title={activeUrl ? 'Mở trên GitHub' : 'Đọc tệp nguồn'}
                        aria-label={`Mở ${proof.path}`}
                        onClick={e => {
                          e.stopPropagation()
                          openExternalSource(proof)
                        }}
                      >
                        ↗
                      </button>
                    </div>
                  </div>
                )
              })}
            </div>
          </div>
        </div>

        {/* D) INTEGRATED MINI CODE VIEWER */}
        <div className="sr-ei-code-card">
          <div className="sr-ei-code-head">
            <div className="sr-ei-code-head-left">
              <span className="sr-ei-code-path" title={activeProof?.path ?? ''}>
                {activeProof?.path ?? 'Chọn bằng chứng để xem mã nguồn'}
              </span>
              {activeProof && (
                <span className="sr-ei-lang-tag">{detectLanguage(activeProof.path)}</span>
              )}
            </div>
            <div className="sr-ei-code-actions">
              <button
                type="button"
                className={`sr-ei-mini-btn${copied ? ' is-copied' : ''}`}
                disabled={!source?.content}
                onClick={() => void handleCopy()}
              >
                {copied ? (
                  <span>✓ Đã chép</span>
                ) : (
                  <>
                    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                      <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
                      <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
                    </svg>
                    <span>Copy</span>
                  </>
                )}
              </button>
              <button
                type="button"
                className="sr-ei-mini-btn is-open-src"
                disabled={!activeProof}
                onClick={() => openExternalSource(activeProof)}
              >
                <span>Mở nguồn</span>
                <span aria-hidden="true">↗</span>
              </button>
            </div>
          </div>

          <div ref={codeScrollRef} className="sr-ei-code-scroll sr-ei-slim-scroll">
            {source ? (
              <table className="sr-ei-code-table" key={`${source.path}:${source.line_start}`}>
                <tbody>
                  {codeLines.map((line, i) => {
                    const lineNum = codeStartLine + i
                    const isMatch =
                      matchStart > 0 && lineNum >= matchStart && lineNum <= matchEnd
                    return (
                      <tr key={lineNum} className={`sr-ei-code-line${isMatch ? ' is-match' : ''}`}>
                        <td className="sr-ei-code-gutter">{lineNum}</td>
                        <td className="sr-ei-code-text">{renderHighlightedLine(line, i)}</td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            ) : activeProof ? (
              <div className="sr-ei-code-status">Đang tải trích đoạn mã nguồn…</div>
            ) : (
              <div className="sr-ei-code-status">Không có trích đoạn nguồn để hiển thị.</div>
            )}
          </div>

          {footerSummary && (
            <div className="sr-ei-code-foot" title={footerSummary}>
              <span className="sr-ei-dot" aria-hidden="true" />
              <span className="sr-ei-code-reason">{footerSummary}</span>
            </div>
          )}
        </div>
      </div>
    </aside>
  )
}
