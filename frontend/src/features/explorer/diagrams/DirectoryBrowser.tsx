import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type MouseEvent as ReactMouseEvent, type ReactNode } from 'react'
import { useSearchParams } from 'react-router-dom'
import type { components } from '../../../types/generated'
import { productRequest } from '../../auth/authClient'
import { FormNotice } from '../../auth/AuthViews'
import './directory.css'

type Page = components['schemas']['DirectoryPage']
type Entry = components['schemas']['DirectoryEntry']
type Source = components['schemas']['SourceRange']
type RepoCommit = components['schemas']['RepositoryCommit']
type RepoPullRequest = components['schemas']['RepositoryPullRequest']

const failure = (cause: unknown) =>
  cause instanceof Error ? cause.message : 'Chưa mở được thư mục. Hãy thử lại.'

const LANG_BY_EXT: Record<string, string> = {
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
  conf: 'Config',
  ini: 'Config',
  env: 'Config',
}

const CODE_KEYWORDS = new Set([
  'from', 'import', 'def', 'async', 'await', 'return', 'class', 'with', 'as',
  'export', 'default', 'function', 'interface', 'type', 'const', 'let', 'var',
  'if', 'else', 'elif', 'for', 'in', 'try', 'catch', 'finally', 'raise', 'throw',
  'new', 'public', 'private', 'protected', 'static', 'void', 'assert', 'True',
  'False', 'None', 'true', 'false', 'null',
])

const HIDDEN_CONFIG_NAMES = new Set([
  'docker-compose.yml', 'docker-compose.yaml', 'compose.yml', 'compose.yaml',
  'pyproject.toml', 'ruff.toml', 'alembic.ini', 'uv.lock', 'package-lock.json',
])

function isHiddenLike(name: string): boolean {
  return name.startsWith('.') || HIDDEN_CONFIG_NAMES.has(name.toLowerCase())
}

function detectFileLang(name: string): string {
  const low = name.toLowerCase()
  if (low.startsWith('dockerfile')) return 'Docker'
  if (low === 'makefile') return 'Makefile'
  if (low === 'caddyfile') return 'Caddy'
  const dot = name.lastIndexOf('.')
  if (dot <= 0) return name.startsWith('.') ? 'Config' : 'Tệp'
  return LANG_BY_EXT[name.slice(dot + 1).toLowerCase()] ?? 'Tệp'
}

function extractRealPrTag(message?: string | null): string | null {
  const first = (message ?? '').split('\n')[0]?.trim() ?? ''
  const mergeMatch = first.match(/Merge pull request #(\d+)/i)
  if (mergeMatch?.[1]) return `PR #${mergeMatch[1]}`
  const squashMatch = first.match(/\(#(\d+)\)\s*$/)
  if (squashMatch?.[1]) return `PR #${squashMatch[1]}`
  return null
}

function formatRelativeTime(iso?: string | null): string {
  if (!iso) return ''
  const ts = Date.parse(iso)
  if (Number.isNaN(ts)) return ''
  const diffSec = Math.max(0, Math.floor((Date.now() - ts) / 1000))
  if (diffSec < 60) return 'vừa xong'
  const mins = Math.floor(diffSec / 60)
  if (mins < 60) return `${mins} phút trước`
  const hours = Math.floor(mins / 60)
  if (hours < 24) return `${hours} giờ trước`
  const days = Math.floor(hours / 24)
  if (days < 30) return `${days} ngày trước`
  return new Date(ts).toLocaleDateString('vi-VN')
}

const TOKEN_RE =
  /(#.*$|\/\/.*$)|("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')|(\b[A-Za-z_][A-Za-z0-9_]*)(?=\s*\()|(\b[A-Za-z_][A-Za-z0-9_]*\b)/g

function renderHighlightedCode(line: string, rowIdx: number): ReactNode {
  if (!line) return ' '
  if (/^\s*(#|\/\/)/.test(line)) {
    return <span className="sr-dir-tok-comment">{line}</span>
  }
  const nodes: ReactNode[] = []
  let last = 0
  let tIdx = 0
  TOKEN_RE.lastIndex = 0
  let match: RegExpExecArray | null
  while ((match = TOKEN_RE.exec(line)) !== null) {
    if (match.index > last) nodes.push(line.slice(last, match.index))
    const [full, comment, str, fnName, word] = match
    const key = `${rowIdx}-${tIdx++}`
    if (comment) {
      nodes.push(<span key={key} className="sr-dir-tok-comment">{comment}</span>)
    } else if (str) {
      nodes.push(<span key={key} className="sr-dir-tok-str">{str}</span>)
    } else if (fnName) {
      nodes.push(
        <span key={key} className={CODE_KEYWORDS.has(fnName) ? 'sr-dir-tok-kw' : 'sr-dir-tok-fn'}>
          {fnName}
        </span>,
      )
    } else if (word && CODE_KEYWORDS.has(word)) {
      nodes.push(<span key={key} className="sr-dir-tok-kw">{word}</span>)
    } else {
      nodes.push(full)
    }
    last = match.index + full.length
  }
  if (last < line.length) nodes.push(line.slice(last))
  return nodes
}

function EntryIcon({ entry }: { entry: Entry }) {
  if (entry.kind === 'directory') {
    const dim = isHiddenLike(entry.name)
    return (
      <svg
        className={`sr-dir-ico ${dim ? 'is-hidden-dir' : 'is-folder'}`}
        width="16"
        height="16"
        viewBox="0 0 24 24"
        fill="currentColor"
        aria-hidden="true"
      >
        <path d="M10 4H4a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-8l-2-2z" />
      </svg>
    )
  }
  const ext = entry.name.split('.').pop()?.toLowerCase() ?? ''
  let tone = 'is-file'
  if (ext === 'py') tone = 'is-py'
  else if (ext === 'ts' || ext === 'tsx') tone = 'is-ts'
  else if (ext === 'js' || ext === 'jsx' || ext === 'mjs') tone = 'is-js'
  else if (ext === 'yml' || ext === 'yaml' || ext === 'json' || ext === 'toml') tone = 'is-cfg'
  else if (ext === 'md') tone = 'is-md'
  return (
    <svg
      className={`sr-dir-ico ${tone}`}
      width="16"
      height="16"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z" />
      <polyline points="14 2 14 8 20 8" />
    </svg>
  )
}

function isUnindexedAssetPath(filePath: string): boolean {
  const normalized = filePath.toLowerCase()
  const baseName = normalized.split('/').pop() ?? normalized
  return (
    baseName === 'package-lock.json' ||
    baseName === 'yarn.lock' ||
    baseName === 'pnpm-lock.yaml' ||
    baseName === 'uv.lock' ||
    baseName === 'poetry.lock' ||
    baseName === 'cargo.lock' ||
    baseName === 'composer.lock' ||
    baseName.endsWith('.lock') ||
    /\.(png|jpe?g|gif|webp|ico|svg|pdf|zip|gz|tar|tgz|7z|rar|woff2?|ttf|eot|otf|mp3|mp4|wav|exe|dll|so|dylib|bin|onnx|pt|pth|pkl|pyc|class|jar|db|sqlite3?)$/.test(
      baseName,
    )
  )
}

export function DirectoryBrowser({
  project,
  commit,
  commits = [],
  pullRequests = [],
  onSelectCommit,
}: {
  project: string
  commit: string
  commits?: RepoCommit[]
  pullRequests?: RepoPullRequest[]
  onSelectCommit?: (sha: string) => void
}) {
  const [params, setParams] = useSearchParams()
  const path = params.get('scope') ?? ''
  const cursor = Math.max(0, Number(params.get('directory_offset') ?? 0) || 0)
  const search = params.get('directory_search') ?? ''
  const file = params.get('path') ?? ''

  const [page, setPage] = useState<{ key: string; value: Page } | null>(null)
  const [query, setQuery] = useState(search)
  const [hidden, setHidden] = useState(false)
  const [typeFilter, setTypeFilter] = useState<'all' | 'directory' | 'file'>('all')
  const [view, setView] = useState<'cards' | 'list'>(() => {
    let remembered: string | null = null
    try {
      remembered = localStorage.getItem(`directory-view:${project}:${commit}`)
    } catch {
      /* ignore storage errors */
    }
    const saved = params.get('directory_view') ?? remembered
    return saved === 'list' ? 'list' : 'cards'
  })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [treeOpen, setTreeOpen] = useState(() =>
    typeof window === 'undefined' ? true : window.innerWidth > 900,
  )
  const [expandedDirs, setExpandedDirs] = useState<Set<string>>(() => {
    const init = new Set<string>([''])
    if (path) {
      const parts = path.split('/')
      for (let i = 1; i <= parts.length; i++) init.add(parts.slice(0, i).join('/'))
    }
    return init
  })
  const [treeCache, setTreeCache] = useState<Record<string, Entry[]>>({})
  const [source, setSource] = useState<Source | null>(null)
  const [fileError, setFileError] = useState('')
  const [copied, setCopied] = useState(false)

  // Version Picker Popover
  const [versionOpen, setVersionOpen] = useState(false)
  const [customSha, setCustomSha] = useState('')
  const [shaError, setShaError] = useState('')
  const versionWrapRef = useRef<HTMLDivElement | null>(null)
  const searchInputRef = useRef<HTMLInputElement | null>(null)

  // Sliding view pill
  const switcherRef = useRef<HTMLDivElement | null>(null)
  const [pillRect, setPillRect] = useState<{ left: number; width: number }>({ left: 2, width: 28 })

  const request = useRef(0)
  const queryKey = `${project}:${commit}:${path}:${cursor}:${search}:${hidden}`

  const listing = useCallback(
    (value: string, offset = 0) => {
      setParams(
        old => {
          const next = new URLSearchParams(old)
          if (value) next.set('directory_search', value)
          else next.delete('directory_search')
          if (offset) next.set('directory_offset', String(offset))
          else next.delete('directory_offset')
          return next
        },
        { replace: true },
      )
    },
    [setParams],
  )

  // Debounced live search syncing input -> URL search param
  useEffect(() => {
    const trimmed = query.trim()
    if (trimmed === search) return
    const timer = window.setTimeout(() => {
      listing(trimmed, 0)
    }, 220)
    return () => window.clearTimeout(timer)
  }, [query, search, listing])

  // Fetch current directory page
  useEffect(() => {
    let live = true
    const loading = window.setTimeout(() => {
      if (live) {
        setBusy(true)
        setError('')
      }
    }, 0)
    const values = new URLSearchParams({
      path,
      cursor: String(cursor),
      search,
      hidden: String(hidden),
    })
    void productRequest<Page>(`/projects/${project}/diagrams/${commit}/directory?${values}`)
      .then(value => {
        if (!live) return
        setPage({ key: queryKey, value })
        if (!search && cursor === 0) {
          setTreeCache(prev => ({ ...prev, [path]: value.entries }))
        }
      })
      .catch(cause => {
        if (live) setError(failure(cause))
      })
      .finally(() => {
        if (live) setBusy(false)
      })
    return () => {
      live = false
      window.clearTimeout(loading)
    }
  }, [project, commit, path, cursor, search, hidden, queryKey])

  // Ensure root directory entries are loaded for the left tree when deep-linked into a subfolder
  useEffect(() => {
    if (!path || treeCache['']) return
    let live = true
    const values = new URLSearchParams({ path: '', cursor: '0', search: '', hidden: String(hidden) })
    void productRequest<Page>(`/projects/${project}/diagrams/${commit}/directory?${values}`)
      .then(value => {
        if (live) setTreeCache(prev => ({ ...prev, '': value.entries }))
      })
      .catch(() => {
        /* ignore background root tree load errors */
      })
    return () => {
      live = false
    }
  }, [path, project, commit, hidden, treeCache])

  // Clear tree cache when hidden toggle changes so tree reflects hidden files
  const prevHiddenRef = useRef(hidden)
  useEffect(() => {
    if (prevHiddenRef.current !== hidden) {
      prevHiddenRef.current = hidden
      setTreeCache({})
    }
  }, [hidden])

  const isUnindexedFile = Boolean(file && isUnindexedAssetPath(file))

  // Fetch file content for inline code viewer
  useEffect(() => {
    if (!file || isUnindexedFile) return
    let live = true
    const epoch = ++request.current
    void productRequest<Source>(
      `/projects/${project}/architecture/system/source?${new URLSearchParams({
        commit,
        path: file,
        start: '1',
        end: '200',
      })}`,
    )
      .then(value => {
        if (live && request.current === epoch) {
          setSource(value)
          setFileError('')
        }
      })
      .catch(() => {
        if (live && request.current === epoch) {
          setFileError('Chưa có nội dung file này trong dữ liệu đã đọc.')
        }
      })
    return () => {
      live = false
    }
  }, [project, commit, file, isUnindexedFile])

  // Close version popover on outside click
  useEffect(() => {
    if (!versionOpen) return
    const onOutside = (event: MouseEvent) => {
      if (versionWrapRef.current && !versionWrapRef.current.contains(event.target as Node)) {
        setVersionOpen(false)
      }
    }
    document.addEventListener('click', onOutside)
    return () => document.removeEventListener('click', onOutside)
  }, [versionOpen])

  // Keyboard shortcuts: '/' focuses search, 'Escape' closes popover / search / code viewer
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const tag = (event.target as HTMLElement | null)?.tagName ?? ''
      if (event.key === '/' && tag !== 'INPUT' && tag !== 'TEXTAREA' && tag !== 'SELECT') {
        event.preventDefault()
        searchInputRef.current?.focus()
      } else if (event.key === 'Escape') {
        if (versionOpen) {
          setVersionOpen(false)
        } else if (file) {
          setParams(
            old => {
              const next = new URLSearchParams(old)
              next.delete('path')
              return next
            },
            { replace: true },
          )
          request.current += 1
        } else if (query) {
          setQuery('')
          listing('', 0)
        }
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [versionOpen, file, query, setParams, listing])

  // Position sliding segmented control pill
  useLayoutEffect(() => {
    const wrap = switcherRef.current
    if (!wrap) return
    const btn = wrap.querySelector<HTMLButtonElement>(`[data-dir-view="${view}"]`)
    if (!btn) return
    setPillRect({ left: btn.offsetLeft, width: btn.offsetWidth })
  }, [view])

  function chooseView(nextView: 'cards' | 'list') {
    setView(nextView)
    try {
      localStorage.setItem(`directory-view:${project}:${commit}`, nextView)
    } catch {
      /* keep URL sync */
    }
    setParams(
      old => {
        const next = new URLSearchParams(old)
        next.set('directory_view', nextView)
        return next
      },
      { replace: true },
    )
  }

  function openFolder(folder: string) {
    setQuery('')
    setSource(null)
    setFileError('')
    setTypeFilter('all')
    request.current += 1
    setExpandedDirs(prev => {
      const next = new Set(prev)
      next.add('')
      if (folder) {
        const segs = folder.split('/')
        for (let i = 1; i <= segs.length; i++) next.add(segs.slice(0, i).join('/'))
      }
      return next
    })
    setParams(old => {
      const next = new URLSearchParams(old)
      if (folder) next.set('scope', folder)
      else next.delete('scope')
      next.delete('path')
      next.delete('directory_offset')
      next.delete('directory_search')
      return next
    })
  }

  function readFile(filePath: string, kind: string) {
    if (kind === 'symlink' || kind === 'submodule') {
      setError('Đây là liên kết. Ứng dụng chỉ hiển thị vị trí và không mở đích liên kết.')
      return
    }
    if (filePath === file) return
    setSource(null)
    setFileError('')
    setCopied(false)
    request.current += 1
    setParams(
      old => {
        const next = new URLSearchParams(old)
        next.set('path', filePath)
        return next
      },
      { replace: true },
    )
  }

  function closeFile() {
    setSource(null)
    setFileError('')
    request.current += 1
    setParams(
      old => {
        const next = new URLSearchParams(old)
        next.delete('path')
        return next
      },
      { replace: true },
    )
  }

  async function toggleTreeFolder(folderPath: string) {
    const isExpanded = expandedDirs.has(folderPath)
    if (folderPath === path && !file && folderPath !== '') {
      setExpandedDirs(prev => {
        const next = new Set(prev)
        if (isExpanded) next.delete(folderPath)
        else next.add(folderPath)
        return next
      })
      return
    }
    setExpandedDirs(prev => new Set(prev).add(folderPath))
    openFolder(folderPath)
    if (!treeCache[folderPath]) {
      try {
        const values = new URLSearchParams({
          path: folderPath,
          cursor: '0',
          search: '',
          hidden: String(hidden),
        })
        const res = await productRequest<Page>(
          `/projects/${project}/diagrams/${commit}/directory?${values}`,
        )
        setTreeCache(prev => ({ ...prev, [folderPath]: res.entries }))
      } catch {
        /* main fetch handles error display */
      }
    }
  }

  function applyCustomSha() {
    const trimmed = customSha.trim().toLowerCase()
    if (!trimmed) return
    if (/^[0-9a-f]{40}$/.test(trimmed)) {
      setShaError('')
      setCustomSha('')
      setVersionOpen(false)
      onSelectCommit?.(trimmed)
      return
    }
    const matched = commits.find(c => c.sha.toLowerCase().startsWith(trimmed))
    if (matched) {
      setShaError('')
      setCustomSha('')
      setVersionOpen(false)
      onSelectCommit?.(matched.sha)
      return
    }
    setShaError('Nhập đủ 40 ký tự SHA hoặc tiền tố khớp commit gần đây.')
  }

  async function copyCurrentCode() {
    if (!source?.content) return
    try {
      await navigator.clipboard.writeText(source.content)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1500)
    } catch {
      /* clipboard blocked */
    }
  }

  function trackSpotlight(event: ReactMouseEvent<HTMLButtonElement>) {
    const rect = event.currentTarget.getBoundingClientRect()
    event.currentTarget.style.setProperty('--mx', `${event.clientX - rect.left}px`)
    event.currentTarget.style.setProperty('--my', `${event.clientY - rect.top}px`)
  }

  const current = page?.key === queryKey ? page.value : null
  const crumbs = path ? path.split('/') : []

  const activeCommitIdx = commits.findIndex(c => c.sha === commit)
  const activeCommitObj = activeCommitIdx >= 0 ? commits[activeCommitIdx] : undefined
  const activePrObj = pullRequests.find(pr => pr.head_sha === commit)
  const activeRealPrTag = activeCommitObj ? extractRealPrTag(activeCommitObj.message) : null
  const versionBadgeTag = activePrObj
    ? `PR #${activePrObj.number}`
    : activeCommitIdx === 0
      ? 'Mới nhất'
      : activeRealPrTag ?? ''

  const filteredEntries = useMemo(() => {
    const list = current?.entries ?? []
    if (typeFilter === 'directory') return list.filter(e => e.kind === 'directory')
    if (typeFilter === 'file') return list.filter(e => e.kind !== 'directory')
    return list
  }, [current?.entries, typeFilter])

  const codeLines = source ? source.content.replace(/\r\n/g, '\n').split('\n') : []
  const codeStart = source?.line_start ?? 1

  function renderTreeBranch(folderPath: string, depth: number): ReactNode {
    const entries = treeCache[folderPath] ?? []
    const sorted = [...entries].sort((a, b) =>
      a.kind === b.kind ? a.name.localeCompare(b.name) : a.kind === 'directory' ? -1 : 1,
    )
    return sorted.map(entry => {
      if (entry.kind === 'directory') {
        const isExpanded = expandedDirs.has(entry.path)
        const isSelected = !file && path === entry.path
        return (
          <div key={entry.path}>
            <button
              type="button"
              className={`sr-dir-tree-node${isSelected ? ' is-selected' : ''}`}
              style={{ paddingLeft: `${depth * 14 + 8}px` }}
              onClick={() => void toggleTreeFolder(entry.path)}
            >
              <svg
                className={`sr-dir-tree-chev${isExpanded ? ' is-open' : ''}`}
                width="12"
                height="12"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                aria-hidden="true"
              >
                <path d="m9 18 6-6-6-6" />
              </svg>
              <EntryIcon entry={entry} />
              <span className="sr-dir-tree-name">{entry.name}</span>
            </button>
            {isExpanded && renderTreeBranch(entry.path, depth + 1)}
          </div>
        )
      }
      const isSelectedFile = file === entry.path
      return (
        <button
          key={entry.path}
          type="button"
          className={`sr-dir-tree-node is-leaf${isSelectedFile ? ' is-selected' : ''}`}
          style={{ paddingLeft: `${depth * 14 + 24}px` }}
          onClick={() => readFile(entry.path, entry.kind)}
        >
          <EntryIcon entry={entry} />
          <span className="sr-dir-tree-name">{entry.name}</span>
        </button>
      )
    })
  }

  return (
    <section className="sr-dir-shell" aria-label="Cấu trúc mã nguồn" aria-busy={busy}>
      {/* ==================== 1. UNIFIED 52px EXPLORER TOOLBAR ==================== */}
      <div className="sr-dir-toolbar">
        <div className="sr-dir-tb-left">
          {/* Version Picker Pill */}
          <div className="sr-dir-ver-wrap" ref={versionWrapRef}>
            <button
              type="button"
              className={`sr-dir-ver-btn${versionOpen ? ' is-open' : ''}`}
              aria-expanded={versionOpen}
              onClick={e => {
                e.stopPropagation()
                setVersionOpen(v => !v)
                setShaError('')
              }}
            >
              <svg
                className="sr-dir-ver-ico"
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
                <line x1="6" y1="3" x2="6" y2="15" />
                <circle cx="18" cy="6" r="3" />
                <circle cx="6" cy="18" r="3" />
                <path d="M18 9a9 9 0 0 1-9 9" />
              </svg>
              <span className="sr-dir-ver-text">
                {versionBadgeTag ? `${versionBadgeTag} · ${commit.slice(0, 7)}` : commit.slice(0, 7)}
              </span>
              <svg
                className="sr-dir-chev"
                width="14"
                height="14"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                aria-hidden="true"
              >
                <path d="m6 9 6 6 6-6" />
              </svg>
            </button>

            <div className={`sr-dir-popover${versionOpen ? ' is-open' : ''}`}>
              {onSelectCommit && (
                <form
                  className="sr-dir-sha-form"
                  onSubmit={e => {
                    e.preventDefault()
                    applyCustomSha()
                  }}
                >
                  <input
                    type="text"
                    value={customSha}
                    onChange={e => {
                      setCustomSha(e.target.value)
                      if (shaError) setShaError('')
                    }}
                    placeholder="Dán mã SHA phiên bản khác..."
                    aria-label="Dán mã SHA phiên bản khác"
                  />
                  <button type="submit" className="sr-dir-sha-submit">
                    Chuyển
                  </button>
                </form>
              )}
              {shaError && <div className="sr-dir-sha-err">{shaError}</div>}

              {pullRequests.length > 0 && (
                <>
                  <div className="sr-dir-pop-heading">PULL REQUEST ĐANG MỞ</div>
                  <div className="sr-dir-pop-list sr-dir-slim-scroll">
                    {pullRequests.slice(0, 6).map(pr => {
                      const active = commit === pr.head_sha
                      return (
                        <button
                          key={`pr-${pr.number}-${pr.head_sha}`}
                          type="button"
                          className={`sr-dir-commit-opt${active ? ' is-active' : ''}`}
                          onClick={() => {
                            setVersionOpen(false)
                            onSelectCommit?.(pr.head_sha)
                          }}
                        >
                          <div className="sr-dir-commit-main">
                            <div className="sr-dir-commit-top">
                              <span className="sr-dir-commit-tag is-pr">PR #{pr.number}</span>
                              <span className="sr-dir-commit-sha">{pr.head_sha.slice(0, 7)}</span>
                              <span className="sr-dir-commit-time">{pr.head_ref}</span>
                            </div>
                            <div className="sr-dir-commit-msg">{pr.title}</div>
                          </div>
                          {active && <span className="sr-dir-commit-check">✓</span>}
                        </button>
                      )
                    })}
                  </div>
                </>
              )}

              <div className="sr-dir-pop-heading">COMMIT CỦA DỰ ÁN</div>
              <div className="sr-dir-pop-list sr-dir-slim-scroll">
                {commits.length === 0 ? (
                  <div className="sr-dir-pop-empty">Đang xem commit {commit.slice(0, 10)}.</div>
                ) : (
                  commits.slice(0, 10).map((item, idx) => {
                    const active = item.sha === commit
                    const firstLine = (item.message ?? '').split('\n')[0]?.trim() || 'Commit'
                    const prTag = extractRealPrTag(item.message)
                    return (
                      <button
                        key={item.sha}
                        type="button"
                        className={`sr-dir-commit-opt${active ? ' is-active' : ''}`}
                        onClick={() => {
                          setVersionOpen(false)
                          onSelectCommit?.(item.sha)
                        }}
                      >
                        <span className="sr-dir-commit-main">
                          <span className="sr-dir-commit-top">
                            {idx === 0 && <span className="sr-dir-commit-tag">Mới nhất</span>}
                            {prTag && <span className="sr-dir-commit-tag is-pr">{prTag}</span>}
                            <span className="sr-dir-commit-sha">{item.sha.slice(0, 7)}</span>
                            <span className="sr-dir-commit-time">
                              {formatRelativeTime(item.date)}
                            </span>
                          </span>
                          <span className="sr-dir-commit-msg">{firstLine}</span>
                        </span>
                        {active && <span className="sr-dir-commit-check">✓</span>}
                      </button>
                    )
                  })
                )}
              </div>
            </div>
          </div>

          <span className="sr-dir-sep" aria-hidden="true" />

          {/* Folder Tree Toggle */}
          <button
            type="button"
            className={`sr-dir-icon-btn${treeOpen ? ' is-active' : ''}`}
            title="Ẩn/hiện cây thư mục"
            aria-label="Ẩn/hiện cây thư mục"
            aria-expanded={treeOpen}
            onClick={() => setTreeOpen(v => !v)}
          >
            <svg
              width="16"
              height="16"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <rect x="3" y="3" width="18" height="18" rx="2" />
              <line x1="9" y1="3" x2="9" y2="21" />
            </svg>
          </button>

          {/* Interactive Breadcrumb */}
          <nav className="sr-dir-crumb" aria-label="Đường dẫn thư mục">
            <button
              type="button"
              className={!path && !file ? 'is-current' : ''}
              onClick={() => openFolder('')}
            >
              Dự án
            </button>
            {crumbs.map((seg, i) => {
              const target = crumbs.slice(0, i + 1).join('/')
              const isLast = !file && i === crumbs.length - 1
              return (
                <span key={target} className="sr-dir-crumb-part">
                  <span className="sr-dir-crumb-slash">/</span>
                  <button
                    type="button"
                    className={isLast ? 'is-current' : ''}
                    onClick={() => openFolder(target)}
                  >
                    {seg}
                  </button>
                </span>
              )
            })}
            {file && (
              <span className="sr-dir-crumb-part">
                <span className="sr-dir-crumb-slash">/</span>
                <span className="sr-dir-crumb-file">{file.split('/').pop()}</span>
              </span>
            )}
          </nav>
        </div>

        {/* Right Controls: Live Search + Hidden Toggle + View Switcher */}
        <div className="sr-dir-tb-right">
          <div className="sr-dir-search-wrap">
            <svg
              className="sr-dir-search-ico"
              width="14"
              height="14"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              aria-hidden="true"
            >
              <circle cx="11" cy="11" r="8" />
              <path d="m21 21-4.3-4.3" />
            </svg>
            <input
              ref={searchInputRef}
              type="text"
              value={query}
              onChange={e => {
                setQuery(e.target.value)
                if (file) closeFile()
              }}
              onKeyDown={e => {
                if (e.key === 'Enter') {
                  e.preventDefault()
                  listing(query.trim(), 0)
                }
              }}
              placeholder="Tìm file, thư mục..."
              aria-label="Tìm file hoặc thư mục trong dự án"
              maxLength={120}
            />
            {query ? (
              <button
                type="button"
                className="sr-dir-search-clear"
                aria-label="Xóa tìm kiếm"
                onClick={() => {
                  setQuery('')
                  listing('', 0)
                }}
              >
                ✕
              </button>
            ) : (
              <kbd className="sr-dir-search-kbd">/</kbd>
            )}
          </div>

          <button
            type="button"
            className={`sr-dir-hidden-btn${hidden ? ' is-active' : ''}`}
            aria-pressed={hidden}
            onClick={() => {
              setHidden(v => !v)
              listing(search, 0)
            }}
          >
            <svg
              width="14"
              height="14"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z" />
              <circle cx="12" cy="12" r="3" />
            </svg>
            <span>Tệp ẩn</span>
            {(current?.hidden_count ?? 0) > 0 && (
              <span className="sr-dir-hidden-cnt">· {current!.hidden_count}</span>
            )}
          </button>

          <div className="sr-dir-view-sw" ref={switcherRef}>
            <div
              className="sr-dir-view-pill"
              style={{
                width: `${pillRect.width}px`,
                transform: `translateX(${pillRect.left - 2}px)`,
              }}
              aria-hidden="true"
            />
            <button
              type="button"
              data-dir-view="cards"
              className={view === 'cards' ? 'is-active' : ''}
              title="Dạng thẻ (Grid)"
              aria-label="Dạng thẻ"
              onClick={() => chooseView('cards')}
            >
              <svg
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
                <rect x="3" y="3" width="7" height="7" rx="1" />
                <rect x="14" y="3" width="7" height="7" rx="1" />
                <rect x="3" y="14" width="7" height="7" rx="1" />
                <rect x="14" y="14" width="7" height="7" rx="1" />
              </svg>
            </button>
            <button
              type="button"
              data-dir-view="list"
              className={view === 'list' ? 'is-active' : ''}
              title="Dạng danh sách (List)"
              aria-label="Dạng danh sách"
              onClick={() => chooseView('list')}
            >
              <svg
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
                <line x1="8" y1="6" x2="21" y2="6" />
                <line x1="8" y1="12" x2="21" y2="12" />
                <line x1="8" y1="18" x2="21" y2="18" />
                <line x1="3" y1="6" x2="3.01" y2="6" />
                <line x1="3" y1="12" x2="3.01" y2="12" />
                <line x1="3" y1="18" x2="3.01" y2="18" />
              </svg>
            </button>
          </div>
        </div>
      </div>

      {error && (
        <div className="sr-dir-notice">
          <FormNotice error>{error}</FormNotice>
        </div>
      )}

      {/* ==================== 2. SPLIT-PANE FILE EXPLORER ==================== */}
      <div className="sr-dir-split">
        {/* LEFT PANEL: INTERACTIVE FOLDER TREE */}
        <aside className={`sr-dir-tree-pane${treeOpen ? '' : ' is-collapsed'}`} aria-label="Cây thư mục">
          <div className="sr-dir-tree-inner">
            <div className="sr-dir-tree-head">
              <span>CÂY THƯ MỤC</span>
              <button
                type="button"
                onClick={() => setExpandedDirs(new Set(['']))}
              >
                Thu gọn
              </button>
            </div>
            <div className="sr-dir-tree-body sr-dir-slim-scroll">
              <button
                type="button"
                className={`sr-dir-tree-node${!path && !file ? ' is-selected' : ''}`}
                style={{ paddingLeft: '6px' }}
                onClick={() => openFolder('')}
              >
                <svg
                  className={`sr-dir-tree-chev${expandedDirs.has('') ? ' is-open' : ''}`}
                  width="12"
                  height="12"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  aria-hidden="true"
                >
                  <path d="m9 18 6-6-6-6" />
                </svg>
                <svg className="sr-dir-ico is-folder" width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
                  <path d="M10 4H4a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-8l-2-2z" />
                </svg>
                <span className="sr-dir-tree-name">Dự án</span>
              </button>
              {expandedDirs.has('') && renderTreeBranch('', 1)}
            </div>
          </div>
        </aside>

        {/* RIGHT PANEL: CONTENT OR INLINE CODE VIEWER */}
        <div className="sr-dir-main">
          {file ? (
            <div className="sr-dir-viewer">
              <div className="sr-dir-viewer-head">
                <div className="sr-dir-viewer-meta">
                  <button type="button" className="sr-dir-back-btn" onClick={closeFile}>
                    ← Quay lại
                  </button>
                  <span className="sr-dir-viewer-path" title={file}>{file}</span>
                  <span className="sr-dir-viewer-tag">{detectFileLang(file.split('/').pop() ?? file)}</span>
                  {!isUnindexedFile && source && (
                    <span className="sr-dir-viewer-range">
                      L{source.line_start}–{source.line_end}
                    </span>
                  )}
                </div>
                <button
                  type="button"
                  className={`sr-dir-copy-btn${copied ? ' is-copied' : ''}`}
                  disabled={isUnindexedFile || !source?.content}
                  onClick={() => void copyCurrentCode()}
                >
                  {copied ? '✓ Đã chép' : 'Sao chép'}
                </button>
              </div>
              <div className="sr-dir-viewer-scroll sr-dir-slim-scroll">
                {isUnindexedFile ? (
                  <div className="sr-dir-viewer-msg">
                    Tệp khóa phụ thuộc hoặc tệp nhị phân không được lập chỉ mục nội dung để tối ưu
                    tốc độ phân tích.
                  </div>
                ) : fileError ? (
                  <div className="sr-dir-viewer-msg">{fileError}</div>
                ) : source?.path === file ? (
                  <table className="sr-dir-code-table">
                    <tbody>
                      {codeLines.map((line, idx) => (
                        <tr key={idx}>
                          <td className="sr-dir-code-gutter">{codeStart + idx}</td>
                          <td className="sr-dir-code-text">{renderHighlightedCode(line, idx)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                ) : (
                  <div className="sr-dir-viewer-msg" role="status">Đang mở file…</div>
                )}
              </div>
            </div>
          ) : (
            <>
              {/* SUB-STRIP (34px) */}
              <div className="sr-dir-substrip">
                <div className="sr-dir-summary">
                  {busy ? (
                    'Đang tải thư mục…'
                  ) : search ? (
                    <>
                      Tìm thấy <strong>{filteredEntries.length}</strong> kết quả cho{' '}
                      <code>&ldquo;{search}&rdquo;</code>
                    </>
                  ) : current ? (
                    <>
                      <strong>{filteredEntries.length}</strong>
                      {typeFilter === 'all' && current.total !== filteredEntries.length
                        ? ` / ${current.total}`
                        : ''}{' '}
                      mục
                      {hidden && current.hidden_count > 0 && (
                        <span className="sr-dir-summary-accent">
                          {' '}· gồm {current.hidden_count} tệp ẩn
                        </span>
                      )}
                    </>
                  ) : (
                    ''
                  )}
                </div>

                <div className="sr-dir-sub-right">
                  {current && (cursor > 0 || current.next_cursor) && (
                    <div className="sr-dir-pager">
                      <button
                        type="button"
                        disabled={busy || cursor === 0}
                        onClick={() => listing(search, Math.max(0, cursor - 48))}
                      >
                        ‹
                      </button>
                      <span>Trang {Math.floor(cursor / 48) + 1}</span>
                      <button
                        type="button"
                        disabled={busy || !current.next_cursor}
                        onClick={() => listing(search, Number(current.next_cursor))}
                      >
                        ›
                      </button>
                    </div>
                  )}

                  <div className="sr-dir-tfilters">
                    {(
                      [
                        ['all', 'Tất cả'],
                        ['directory', 'Thư mục'],
                        ['file', 'Tệp'],
                      ] as const
                    ).map(([id, label]) => (
                      <button
                        key={id}
                        type="button"
                        className={typeFilter === id ? 'is-active' : ''}
                        onClick={() => setTypeFilter(id)}
                      >
                        {label}
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              {current && !current.complete && (
                <div className="sr-dir-warn">
                  Danh sách chưa đầy đủ vì một số phần của dự án chưa được đọc.
                </div>
              )}

              {/* FOLDER CONTENTS */}
              <div className="sr-dir-content sr-dir-slim-scroll">
                {!busy && filteredEntries.length === 0 ? (
                  <div className="sr-dir-empty">
                    <p>Không có tệp hoặc thư mục nào khớp.</p>
                    <small>Thử xóa từ khóa tìm kiếm hoặc bật &ldquo;Tệp ẩn&rdquo;.</small>
                  </div>
                ) : view === 'cards' ? (
                  <div className="sr-dir-grid">
                    {filteredEntries.map((entry, idx) => {
                      const isDir = entry.kind === 'directory'
                      const isHid = isHiddenLike(entry.name)
                      const metaLeft = isDir
                        ? entry.files_inside != null
                          ? `${entry.files_inside} file`
                          : 'Thư mục'
                        : entry.kind === 'symlink'
                          ? 'Liên kết'
                          : entry.kind === 'submodule'
                            ? 'Submodule'
                            : detectFileLang(entry.name)
                      const parentDir = entry.path.includes('/')
                        ? entry.path.slice(0, entry.path.lastIndexOf('/'))
                        : 'Dự án'
                      return (
                        <button
                          key={entry.path}
                          type="button"
                          className="sr-dir-card"
                          style={{ animationDelay: `${Math.min(idx * 16, 200)}ms` }}
                          onMouseMove={trackSpotlight}
                          onClick={() =>
                            isDir ? openFolder(entry.path) : readFile(entry.path, entry.kind)
                          }
                        >
                          <div className="sr-dir-card-top">
                            <div className="sr-dir-card-id">
                              <span className="sr-dir-card-ico-box">
                                <EntryIcon entry={entry} />
                              </span>
                              <span className="sr-dir-card-text">
                                <strong title={entry.name}>{entry.name}</strong>
                                <small title={search ? parentDir : isDir ? 'Thư mục' : detectFileLang(entry.name)}>
                                  {search ? parentDir : isDir ? 'Thư mục' : detectFileLang(entry.name)}
                                </small>
                              </span>
                            </div>
                            {isHid && <span className="sr-dir-hid-tag">Ẩn</span>}
                          </div>
                          <div className="sr-dir-card-foot">
                            <span className="sr-dir-card-meta">{metaLeft}</span>
                            <span className="sr-dir-card-go">{isDir ? 'Mở →' : 'Xem →'}</span>
                          </div>
                        </button>
                      )
                    })}
                  </div>
                ) : (
                  <div className="sr-dir-list">
                    {filteredEntries.map((entry, idx) => {
                      const isDir = entry.kind === 'directory'
                      const isHid = isHiddenLike(entry.name)
                      const meta = isDir
                        ? entry.files_inside != null
                          ? `${entry.files_inside} file`
                          : 'Thư mục'
                        : detectFileLang(entry.name)
                      return (
                        <button
                          key={entry.path}
                          type="button"
                          className="sr-dir-list-row"
                          style={{ animationDelay: `${Math.min(idx * 12, 160)}ms` }}
                          onClick={() =>
                            isDir ? openFolder(entry.path) : readFile(entry.path, entry.kind)
                          }
                        >
                          <span className="sr-dir-list-name">
                            <EntryIcon entry={entry} />
                            <strong>{entry.name}</strong>
                            {isHid && <span className="sr-dir-hid-tag">Ẩn</span>}
                          </span>
                          <span className="sr-dir-list-path">{entry.path}</span>
                          <span className="sr-dir-list-meta">{meta}</span>
                        </button>
                      )
                    })}
                  </div>
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </section>
  )
}
