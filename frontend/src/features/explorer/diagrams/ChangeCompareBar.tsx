import { useEffect, useId, useMemo, useRef, useState, type MouseEvent } from 'react'
import type { components } from '../../../types/generated'
import './changeCompareBar.css'

type Commit = components['schemas']['RepositoryCommit']
type PullRequest = components['schemas']['RepositoryPullRequest']

export interface ChangeCompareBarProps {
  commit: string
  commits: Commit[]
  pullRequests: PullRequest[]
  activePr: PullRequest | null
  base: string
  advanced: boolean
  busy: boolean
  running: boolean
  archived: boolean
  onSelectBase: (nextBase: string) => void
  onSelectTarget: (nextTarget: string) => void
  onSwapPair: (nextBase: string, nextTarget: string) => void
  onAnalyze: () => void
}

type PopoverKind = 'base' | 'target' | 'help' | null

const SHA_40_RE = /^[0-9a-f]{40}$/

function formatShortDate(value?: string | null): string {
  if (!value) return ''
  const parsed = Date.parse(value)
  if (Number.isNaN(parsed)) return ''
  const date = new Date(parsed)
  const now = new Date()
  if (date.getFullYear() === now.getFullYear()) {
    return `${date.getDate()}/${date.getMonth() + 1}`
  }
  return `${date.getDate()}/${date.getMonth() + 1}/${date.getFullYear()}`
}

function formatCommitAuthor(item?: Commit | null): string {
  if (!item) return ''
  if (item.author_login) return `@${item.author_login}`
  return item.author_name || ''
}

function extractPrBadge(message?: string | null): string | null {
  if (!message) return null
  const match = message.match(/#(\d+)\b/)
  return match ? `#${match[1]}` : null
}

function normalizeShaInput(raw: string): string {
  return raw.trim().toLowerCase()
}

export function ChangeCompareBar({
  commit,
  commits,
  pullRequests,
  activePr,
  base,
  advanced,
  busy,
  running,
  archived,
  onSelectBase,
  onSelectTarget,
  onSwapPair,
  onAnalyze,
}: ChangeCompareBarProps) {
  const barId = useId()
  const rootRef = useRef<HTMLDivElement | null>(null)
  const baseSearchRef = useRef<HTMLInputElement | null>(null)
  const targetSearchRef = useRef<HTMLInputElement | null>(null)

  const [openMenu, setOpenMenu] = useState<PopoverKind>(null)
  const [baseQuery, setBaseQuery] = useState('')
  const [targetQuery, setTargetQuery] = useState('')
  const [targetTab, setTargetTab] = useState<'commits' | 'prs'>(activePr ? 'prs' : 'commits')

  const recentCommits = useMemo(() => commits.slice(0, 10), [commits])
  const selectedCommit = useMemo(
    () => recentCommits.find(item => item.sha === commit) ?? commits.find(item => item.sha === commit) ?? null,
    [recentCommits, commits, commit],
  )
  const selectedBaseCommit = useMemo(
    () => (advanced && base ? commits.find(item => item.sha === base) ?? null : null),
    [advanced, base, commits],
  )

  const canSwap = Boolean(advanced && base && commit && base !== commit && !busy && !archived)
  const analyzeDisabled = !commit || busy || archived || (advanced && (!base || base === commit))
  const isAnalyzing = busy || running

  // Close popovers on outside click or Escape
  useEffect(() => {
    if (!openMenu) return
    function onPointerDown(event: PointerEvent) {
      if (rootRef.current && !rootRef.current.contains(event.target as Node)) {
        setOpenMenu(null)
      }
    }
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        setOpenMenu(null)
      }
    }
    window.addEventListener('pointerdown', onPointerDown)
    window.addEventListener('keydown', onKeyDown)
    return () => {
      window.removeEventListener('pointerdown', onPointerDown)
      window.removeEventListener('keydown', onKeyDown)
    }
  }, [openMenu])

  // Focus search box when opening Base or Target popover
  useEffect(() => {
    if (openMenu === 'base') {
      window.requestAnimationFrame(() => baseSearchRef.current?.focus())
    } else if (openMenu === 'target') {
      window.requestAnimationFrame(() => targetSearchRef.current?.focus())
    }
  }, [openMenu])

  function handleMouseMove(event: MouseEvent<HTMLDivElement>) {
    const el = rootRef.current
    if (!el) return
    const rect = el.getBoundingClientRect()
    el.style.setProperty('--mx', `${Math.round(event.clientX - rect.left)}px`)
    el.style.setProperty('--my', `${Math.round(event.clientY - rect.top)}px`)
  }

  function toggleMenu(kind: Exclude<PopoverKind, null>) {
    setOpenMenu(prev => {
      const next = prev === kind ? null : kind
      if (next === 'base') setBaseQuery('')
      if (next === 'target') {
        setTargetQuery('')
        setTargetTab(activePr && pullRequests.length > 0 ? 'prs' : 'commits')
      }
      return next
    })
  }

  // Base filtering + custom 40-char SHA paste detection
  const normalizedBaseSha = normalizeShaInput(baseQuery)
  const baseCustomShaValid =
    SHA_40_RE.test(normalizedBaseSha) &&
    normalizedBaseSha !== commit &&
    !recentCommits.some(c => c.sha === normalizedBaseSha)

  const filteredBaseCommits = useMemo(() => {
    const q = baseQuery.trim().toLowerCase()
    if (!q) return recentCommits
    return recentCommits.filter(item => {
      const hay = `${item.sha} ${item.message ?? ''} ${item.author_login ?? ''} ${item.author_name ?? ''}`.toLowerCase()
      return hay.includes(q)
    })
  }, [recentCommits, baseQuery])

  // Target filtering + custom 40-char SHA paste detection
  const normalizedTargetSha = normalizeShaInput(targetQuery)
  const targetCustomShaValid =
    SHA_40_RE.test(normalizedTargetSha) &&
    !recentCommits.some(c => c.sha === normalizedTargetSha) &&
    !pullRequests.some(pr => pr.head_sha === normalizedTargetSha)

  const filteredTargetCommits = useMemo(() => {
    const q = targetQuery.trim().toLowerCase()
    if (!q) return recentCommits
    return recentCommits.filter(item => {
      const hay = `${item.sha} ${item.message ?? ''} ${item.author_login ?? ''} ${item.author_name ?? ''}`.toLowerCase()
      return hay.includes(q)
    })
  }, [recentCommits, targetQuery])

  const filteredPullRequests = useMemo(() => {
    const q = targetQuery.trim().toLowerCase()
    if (!q) return pullRequests
    return pullRequests.filter(pr => {
      const hay = `#${pr.number} ${pr.title} ${pr.head_ref} ${pr.base_ref} ${pr.head_sha} ${pr.author_login ?? ''}`.toLowerCase()
      return hay.includes(q)
    })
  }, [pullRequests, targetQuery])

  // Display summary for Target trigger
  const targetPrBadge = activePr
    ? `#${activePr.number}`
    : extractPrBadge(selectedCommit?.message)
  const targetBadgeText = targetPrBadge ?? (commit ? commit.slice(0, 7) : '—')
  const targetBadgeKind = targetPrBadge ? 'pr' : 'sha'
  const targetTitle = activePr
    ? activePr.title
    : selectedCommit?.message?.trim() || (commit ? `Phiên bản ${commit.slice(0, 10)}` : 'Chọn commit hoặc PR…')

  const targetMetaParts: string[] = []
  if (activePr) {
    if (activePr.author_login) targetMetaParts.push(`@${activePr.author_login}`)
    targetMetaParts.push(`${activePr.head_ref} → ${activePr.base_ref}`)
  } else if (selectedCommit) {
    const who = formatCommitAuthor(selectedCommit)
    const when = formatShortDate(selectedCommit.date)
    if (who) targetMetaParts.push(who)
    if (when) targetMetaParts.push(when)
  }
  const targetMetaText = targetMetaParts.join(' · ')

  // Display summary for Base trigger
  const baseIsCustom = Boolean(advanced && base)
  const baseLabel = baseIsCustom
    ? selectedBaseCommit?.message?.trim() || 'Mốc tùy chỉnh'
    : activePr
      ? `Nhánh ${activePr.base_ref} (PR)`
      : 'Commit cha (tự động)'

  return (
    <section
      ref={rootRef}
      className={`sr-ccb${isAnalyzing ? ' is-analyzing' : ''}`}
      aria-label="Thanh chọn mốc so sánh thay đổi và ảnh hưởng"
      onMouseMove={handleMouseMove}
    >
      <div className="sr-ccb-row">
        {/* 1. LEFT: BASE SELECTOR */}
        <div className="sr-ccb-slot sr-ccb-base-slot">
          <button
            type="button"
            id={`${barId}-base-trigger`}
            className={`sr-ccb-trigger${openMenu === 'base' ? ' is-open' : ''}${baseIsCustom ? ' is-custom' : ''}`}
            aria-haspopup="listbox"
            aria-expanded={openMenu === 'base'}
            aria-controls={`${barId}-base-popover`}
            disabled={busy}
            onClick={() => toggleMenu('base')}
          >
            <span className="sr-ccb-trigger-top">
              <span className="sr-ccb-kicker">So sánh từ</span>
              {baseIsCustom && <code className="sr-ccb-micro-sha">{base.slice(0, 7)}</code>}
              {!baseIsCustom && activePr && <code className="sr-ccb-micro-sha">{activePr.base_sha.slice(0, 7)}</code>}
            </span>
            <span className="sr-ccb-trigger-main">
              <span className="sr-ccb-base-icon" aria-hidden="true">
                <svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="1.6">
                  <circle cx="8" cy="8" r="2.75" />
                  <path d="M1.5 8h3.75M10.75 8h3.75" strokeLinecap="round" />
                </svg>
              </span>
              <span className="sr-ccb-trigger-text">{baseLabel}</span>
              <span className="sr-ccb-chevron" aria-hidden="true">
                <svg viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" strokeWidth="1.7">
                  <path d="M4.25 6.25 8 10l3.75-3.75" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              </span>
            </span>
          </button>

          {/* BASE POPOVER */}
          <div
            id={`${barId}-base-popover`}
            className={`sr-ccb-popover sr-ccb-popover-base${openMenu === 'base' ? ' is-open' : ''}`}
            role="dialog"
            aria-label="Chọn phiên bản mốc so sánh"
            hidden={openMenu !== 'base'}
          >
            <div className="sr-ccb-search-wrap">
              <svg className="sr-ccb-search-icon" viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
                <circle cx="7" cy="7" r="4.5" />
                <path d="m10.5 10.5 3 3" strokeLinecap="round" />
              </svg>
              <input
                ref={baseSearchRef}
                type="text"
                className="sr-ccb-search-input"
                value={baseQuery}
                onChange={e => setBaseQuery(e.target.value)}
                onKeyDown={e => {
                  if (e.key === 'Enter' && baseCustomShaValid) {
                    e.preventDefault()
                    onSelectBase(normalizedBaseSha)
                    setOpenMenu(null)
                  }
                }}
                placeholder="Tìm commit hoặc dán SHA 40 ký tự…"
                spellCheck={false}
                aria-label="Tìm commit mốc hoặc dán mã SHA 40 ký tự"
              />
            </div>

            <div className="sr-ccb-list" role="listbox" aria-label="Danh sách phiên bản mốc">
              {baseCustomShaValid && (
                <button
                  type="button"
                  role="option"
                  aria-selected={false}
                  className="sr-ccb-opt is-sha-action"
                  onClick={() => {
                    onSelectBase(normalizedBaseSha)
                    setOpenMenu(null)
                  }}
                >
                  <code className="sr-ccb-badge is-amber">{normalizedBaseSha.slice(0, 7)}</code>
                  <span className="sr-ccb-opt-body">
                    <strong>Dùng mã commit tùy chỉnh</strong>
                    <small>{normalizedBaseSha}</small>
                  </span>
                </button>
              )}

              <button
                type="button"
                role="option"
                aria-selected={!baseIsCustom}
                className={`sr-ccb-opt${!baseIsCustom ? ' is-selected' : ''}`}
                onClick={() => {
                  onSelectBase('')
                  setOpenMenu(null)
                }}
              >
                <span className="sr-ccb-badge is-auto">AUTO</span>
                <span className="sr-ccb-opt-body">
                  <strong>
                    {activePr ? `Nhánh gốc PR (${activePr.base_ref})` : 'Commit cha gần nhất (Tự động)'}
                  </strong>
                  <small>
                    {activePr
                      ? `So toàn bộ nhánh ${activePr.head_ref} với ${activePr.base_sha.slice(0, 7)}`
                      : 'Mặc định so với phiên bản ngay trước commit đích'}
                  </small>
                </span>
                {!baseIsCustom && <span className="sr-ccb-check" aria-hidden="true">✓</span>}
              </button>

              <div className="sr-ccb-group-label">Commit gần đây ({filteredBaseCommits.length})</div>

              {filteredBaseCommits.length === 0 ? (
                <p className="sr-ccb-empty">Không khớp commit nào. Bạn có thể dán mã SHA 40 ký tự vào ô tìm kiếm.</p>
              ) : (
                filteredBaseCommits.map(item => {
                  const isSameAsTarget = item.sha === commit
                  const isSelected = baseIsCustom && base === item.sha
                  const who = formatCommitAuthor(item)
                  const when = formatShortDate(item.date)
                  return (
                    <button
                      key={item.sha}
                      type="button"
                      role="option"
                      aria-selected={isSelected}
                      disabled={isSameAsTarget}
                      className={`sr-ccb-opt${isSelected ? ' is-selected' : ''}${isSameAsTarget ? ' is-disabled' : ''}`}
                      onClick={() => {
                        onSelectBase(item.sha)
                        setOpenMenu(null)
                      }}
                    >
                      <code className="sr-ccb-badge is-sha">{item.sha.slice(0, 7)}</code>
                      <span className="sr-ccb-opt-body">
                        <strong>{item.message || 'Không có mô tả'}</strong>
                        <small>
                          {isSameAsTarget
                            ? 'Đang là phiên bản đích'
                            : [who, when].filter(Boolean).join(' · ') || item.sha.slice(0, 10)}
                        </small>
                      </span>
                      {isSelected && <span className="sr-ccb-check" aria-hidden="true">✓</span>}
                    </button>
                  )
                })
              )}
            </div>
          </div>
        </div>

        {/* 2. CENTER: ANIMATED ARROW / SWAP */}
        <div className="sr-ccb-arrow-slot">
          {canSwap ? (
            <button
              type="button"
              className="sr-ccb-arrow-btn is-swappable"
              title="Hoán đổi phiên bản gốc và phiên bản đích"
              aria-label="Hoán đổi phiên bản gốc và phiên bản đích"
              onClick={() => onSwapPair(commit, base)}
            >
              <span className="sr-ccb-arrow-icon is-default" aria-hidden="true">
                <svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="1.7">
                  <path d="M3 8h10M9.5 4.5 13 8l-3.5 3.5" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              </span>
              <span className="sr-ccb-arrow-icon is-hover" aria-hidden="true">
                <svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="1.7">
                  <path d="M3 5.5h10M10.5 3 13 5.5 10.5 8M13 10.5H3M5.5 8 3 10.5 5.5 13" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              </span>
            </button>
          ) : (
            <span className={`sr-ccb-arrow-pill${isAnalyzing ? ' is-running' : ''}`} aria-hidden="true">
              <svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="1.7">
                <path d="M3 8h10M9.5 4.5 13 8l-3.5 3.5" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </span>
          )}
        </div>

        {/* 3. MIDDLE-RIGHT: TARGET COMMIT / PR SELECTOR */}
        <div className="sr-ccb-slot sr-ccb-target-slot">
          <button
            type="button"
            id={`${barId}-target-trigger`}
            className={`sr-ccb-trigger${openMenu === 'target' ? ' is-open' : ''}`}
            aria-haspopup="listbox"
            aria-expanded={openMenu === 'target'}
            aria-controls={`${barId}-target-popover`}
            disabled={busy}
            onClick={() => toggleMenu('target')}
          >
            <span className="sr-ccb-trigger-top">
              <span className="sr-ccb-kicker">Kiểm tra thay đổi</span>
              {targetMetaText && <span className="sr-ccb-meta">{targetMetaText}</span>}
            </span>
            <span className="sr-ccb-trigger-main">
              <code className={`sr-ccb-badge ${targetBadgeKind === 'pr' ? 'is-pr' : 'is-sha'}`}>
                {targetBadgeText}
              </code>
              <span className="sr-ccb-trigger-text is-strong">{targetTitle}</span>
              <span className="sr-ccb-chevron" aria-hidden="true">
                <svg viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" strokeWidth="1.7">
                  <path d="M4.25 6.25 8 10l3.75-3.75" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              </span>
            </span>
          </button>

          {/* TARGET POPOVER */}
          <div
            id={`${barId}-target-popover`}
            className={`sr-ccb-popover sr-ccb-popover-target${openMenu === 'target' ? ' is-open' : ''}`}
            role="dialog"
            aria-label="Chọn commit hoặc Pull Request cần kiểm tra"
            hidden={openMenu !== 'target'}
          >
            <div className="sr-ccb-search-wrap">
              <svg className="sr-ccb-search-icon" viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden="true">
                <circle cx="7" cy="7" r="4.5" />
                <path d="m10.5 10.5 3 3" strokeLinecap="round" />
              </svg>
              <input
                ref={targetSearchRef}
                type="text"
                className="sr-ccb-search-input"
                value={targetQuery}
                onChange={e => setTargetQuery(e.target.value)}
                onKeyDown={e => {
                  if (e.key === 'Enter' && targetCustomShaValid) {
                    e.preventDefault()
                    onSelectTarget(normalizedTargetSha)
                    setOpenMenu(null)
                  }
                }}
                placeholder="Tìm commit, PR hoặc dán SHA 40 ký tự…"
                spellCheck={false}
                aria-label="Tìm commit, Pull Request hoặc dán mã SHA 40 ký tự"
              />
            </div>

            <div className="sr-ccb-tabs" role="tablist" aria-label="Nguồn phiên bản">
              <button
                type="button"
                role="tab"
                aria-selected={targetTab === 'commits'}
                className={`sr-ccb-tab${targetTab === 'commits' ? ' is-active' : ''}`}
                onClick={() => setTargetTab('commits')}
              >
                Commit gần đây <span>{recentCommits.length}</span>
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={targetTab === 'prs'}
                className={`sr-ccb-tab${targetTab === 'prs' ? ' is-active' : ''}`}
                onClick={() => setTargetTab('prs')}
              >
                PR đang mở <span>{pullRequests.length}</span>
              </button>
            </div>

            <div className="sr-ccb-list" role="listbox" aria-label="Danh sách phiên bản đích">
              {targetCustomShaValid && (
                <button
                  type="button"
                  role="option"
                  aria-selected={false}
                  className="sr-ccb-opt is-sha-action"
                  onClick={() => {
                    onSelectTarget(normalizedTargetSha)
                    setOpenMenu(null)
                  }}
                >
                  <code className="sr-ccb-badge is-sha">{normalizedTargetSha.slice(0, 7)}</code>
                  <span className="sr-ccb-opt-body">
                    <strong>Mở mã commit tùy chỉnh</strong>
                    <small>{normalizedTargetSha}</small>
                  </span>
                </button>
              )}

              {targetTab === 'commits' ? (
                filteredTargetCommits.length === 0 ? (
                  <p className="sr-ccb-empty">Không có commit nào khớp từ khóa tìm kiếm.</p>
                ) : (
                  filteredTargetCommits.map(item => {
                    const isSelected = !activePr && item.sha === commit
                    const prTag = extractPrBadge(item.message)
                    const who = formatCommitAuthor(item)
                    const when = formatShortDate(item.date)
                    return (
                      <button
                        key={item.sha}
                        type="button"
                        role="option"
                        aria-selected={isSelected}
                        className={`sr-ccb-opt${isSelected ? ' is-selected' : ''}`}
                        onClick={() => {
                          onSelectTarget(item.sha)
                          setOpenMenu(null)
                        }}
                      >
                        <code className={`sr-ccb-badge ${prTag ? 'is-pr' : 'is-sha'}`}>
                          {prTag ?? item.sha.slice(0, 7)}
                        </code>
                        <span className="sr-ccb-opt-body">
                          <strong>{item.message || 'Không có mô tả'}</strong>
                          <small>
                            <code>{item.sha.slice(0, 7)}</code>
                            {who ? ` · ${who}` : ''}
                            {when ? ` · ${when}` : ''}
                          </small>
                        </span>
                        {isSelected && <span className="sr-ccb-check" aria-hidden="true">✓</span>}
                      </button>
                    )
                  })
                )
              ) : filteredPullRequests.length === 0 ? (
                <p className="sr-ccb-empty">
                  {pullRequests.length === 0
                    ? 'Hiện chưa có Pull Request nào đang mở trong kho mã này.'
                    : 'Không có Pull Request nào khớp từ khóa tìm kiếm.'}
                </p>
              ) : (
                filteredPullRequests.map(pr => {
                  const isSelected = pr.head_sha === commit
                  return (
                    <button
                      key={`pr-${pr.number}-${pr.head_sha}`}
                      type="button"
                      role="option"
                      aria-selected={isSelected}
                      className={`sr-ccb-opt${isSelected ? ' is-selected' : ''}`}
                      onClick={() => {
                        onSelectTarget(pr.head_sha)
                        setOpenMenu(null)
                      }}
                    >
                      <code className="sr-ccb-badge is-pr">#{pr.number}</code>
                      <span className="sr-ccb-opt-body">
                        <strong>
                          {pr.title}
                          {pr.draft ? ' · Nháp' : ''}
                        </strong>
                        <small>
                          <code>
                            {pr.head_ref} → {pr.base_ref}
                          </code>
                          {pr.author_login ? ` · @${pr.author_login}` : ''}
                        </small>
                      </span>
                      {isSelected && <span className="sr-ccb-check" aria-hidden="true">✓</span>}
                    </button>
                  )
                })
              )}
            </div>
          </div>
        </div>

        {/* 4. RIGHT: PRIMARY EMERALD CTA + HELP POPOVER */}
        <div className="sr-ccb-actions">
          <button
            type="button"
            className="sr-ccb-cta"
            disabled={analyzeDisabled}
            onClick={onAnalyze}
          >
            <span className={`sr-ccb-cta-icon${isAnalyzing ? ' is-spinning' : ''}`} aria-hidden="true">
              {isAnalyzing ? (
                <svg viewBox="0 0 16 16" width="15" height="15" fill="none" stroke="currentColor" strokeWidth="1.9">
                  <path d="M8 2.25a5.75 5.75 0 1 1-4.88 2.7" strokeLinecap="round" />
                </svg>
              ) : (
                <svg viewBox="0 0 16 16" width="15" height="15" fill="none" stroke="currentColor" strokeWidth="1.7">
                  <circle cx="8" cy="8" r="5.75" />
                  <path d="M8 4.75V8l2.5 1.5" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              )}
            </span>
            <span>
              {busy
                ? 'Đang tiếp nhận…'
                : running
                  ? 'Đang phân tích…'
                  : activePr && !advanced
                    ? `Phân tích PR #${activePr.number}`
                    : 'Phân tích ảnh hưởng'}
            </span>
          </button>

          <div className="sr-ccb-help-wrap">
            <button
              type="button"
              className={`sr-ccb-help-btn${openMenu === 'help' ? ' is-open' : ''}`}
              aria-label="Hướng dẫn cách chọn mốc so sánh"
              aria-haspopup="dialog"
              aria-expanded={openMenu === 'help'}
              aria-controls={`${barId}-help-popover`}
              onClick={() => toggleMenu('help')}
            >
              ?
            </button>

            <div
              id={`${barId}-help-popover`}
              className={`sr-ccb-popover sr-ccb-popover-help${openMenu === 'help' ? ' is-open' : ''}`}
              role="dialog"
              aria-label="Hướng dẫn thanh so sánh"
              hidden={openMenu !== 'help'}
            >
              <div className="sr-ccb-help-title">Cách so sánh thay đổi & ảnh hưởng</div>
              <ul className="sr-ccb-help-list">
                <li>
                  <strong>Mặc định (Tự động):</strong> so commit đích với commit cha ngay trước đó, hoặc so toàn bộ nhánh của Pull Request đang mở với nhánh gốc trước khi merge.
                </li>
                <li>
                  <strong>Mốc tùy chỉnh:</strong> bấm <em>So sánh từ</em> để chọn một commit cũ hơn hoặc dán trực tiếp mã SHA 40 ký tự. Khi chọn mốc tùy chỉnh, bạn có thể bấm nút mũi tên ở giữa để hoán đổi nhanh hai đầu.
                </li>
                <li>
                  <strong>Tải từ cache:</strong> cặp commit đã từng phân tích sẽ tự động hiển thị lại ngay mà không cần chạy lại.
                </li>
              </ul>
              {activePr?.html_url?.startsWith('https://github.com/') && (
                <a
                  className="sr-ccb-help-link"
                  href={activePr.html_url}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  Mở PR #{activePr.number} trên GitHub ↗
                </a>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Bottom 2px emerald progress beam while analyzing */}
      <div className={`sr-ccb-beam${isAnalyzing ? ' is-active' : ''}`} aria-hidden="true" />
    </section>
  )
}
