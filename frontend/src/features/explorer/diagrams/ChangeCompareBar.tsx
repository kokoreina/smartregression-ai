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
  resolvedBase?: string | null
  busy: boolean
  running: boolean
  archived: boolean
  onSelectTarget: (nextTarget: string) => void
  onAnalyze: () => void
}

type PopoverKind = 'target' | 'help' | null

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
  resolvedBase,
  busy,
  running,
  archived,
  onSelectTarget,
  onAnalyze,
}: ChangeCompareBarProps) {
  const barId = useId()
  const rootRef = useRef<HTMLDivElement | null>(null)
  const targetSearchRef = useRef<HTMLInputElement | null>(null)

  const [openMenu, setOpenMenu] = useState<PopoverKind>(null)
  const [targetQuery, setTargetQuery] = useState('')
  const [targetTab, setTargetTab] = useState<'commits' | 'prs'>(activePr ? 'prs' : 'commits')

  const recentCommits = useMemo(() => commits.slice(0, 10), [commits])
  const selectedCommit = useMemo(
    () => recentCommits.find(item => item.sha === commit) ?? commits.find(item => item.sha === commit) ?? null,
    [recentCommits, commits, commit],
  )

  const analyzeDisabled = !commit || busy || archived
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

  // Focus search box when opening Target popover
  useEffect(() => {
    if (openMenu === 'target') {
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
      if (next === 'target') {
        setTargetQuery('')
        setTargetTab(activePr && pullRequests.length > 0 ? 'prs' : 'commits')
      }
      return next
    })
  }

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

  // Display summary for auto-parent Base pill (fixed to parent commit / PR base)
  const baseDisplaySha = activePr?.base_sha || resolvedBase || ''
  const baseLabel = activePr ? `Nhánh ${activePr.base_ref} (PR)` : 'Commit cha (tự động)'

  return (
    <section
      ref={rootRef}
      className={`sr-ccb${isAnalyzing ? ' is-analyzing' : ''}`}
      aria-label="Thanh chọn mốc so sánh thay đổi và ảnh hưởng"
      onMouseMove={handleMouseMove}
    >
      <div className="sr-ccb-row">
        {/* 1. LEFT: FIXED AUTO-PARENT BASE PILL */}
        <div className="sr-ccb-slot sr-ccb-base-slot">
          <div
            className="sr-ccb-static-base"
            title={
              activePr
                ? `So sánh từ nhánh gốc ${activePr.base_ref} (${activePr.base_sha.slice(0, 10)})`
                : 'Luôn tự động so sánh từ commit cha trực tiếp của phiên bản được chọn'
            }
          >
            <span className="sr-ccb-trigger-top">
              <span className="sr-ccb-kicker">So sánh từ</span>
              {baseDisplaySha && <code className="sr-ccb-micro-sha">{baseDisplaySha.slice(0, 7)}</code>}
            </span>
            <span className="sr-ccb-trigger-main">
              <span className="sr-ccb-base-icon" aria-hidden="true">
                <svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="1.6">
                  <circle cx="8" cy="8" r="2.75" />
                  <path d="M1.5 8h3.75M10.75 8h3.75" strokeLinecap="round" />
                </svg>
              </span>
              <span className="sr-ccb-trigger-text">{baseLabel}</span>
            </span>
          </div>
        </div>

        {/* 2. CENTER: DIRECTION ARROW */}
        <div className="sr-ccb-arrow-slot">
          <span className={`sr-ccb-arrow-pill${isAnalyzing ? ' is-running' : ''}`} aria-hidden="true">
            <svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" strokeWidth="1.7">
              <path d="M3 8h10M9.5 4.5 13 8l-3.5 3.5" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </span>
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
                  : activePr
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
                  <strong>So sánh từ Commit cha (tự động):</strong> hệ thống luôn tự động đối chiếu commit được chọn với commit cha trực tiếp ngay trước đó (hoặc so toàn bộ nhánh của Pull Request đang mở với nhánh gốc trước khi merge) để đọc đúng Git diff.
                </li>
                <li>
                  <strong>Chọn commit / PR đích:</strong> bấm ô <em>Kiểm tra thay đổi</em> để chọn một commit gần đây, một Pull Request đang mở hoặc dán trực tiếp mã SHA 40 ký tự.
                </li>
                <li>
                  <strong>Tải từ cache:</strong> commit/PR đã từng phân tích sẽ tự động hiển thị lại ngay mà không cần chạy lại.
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
