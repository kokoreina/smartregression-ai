import { useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import type { components } from '../../types/generated'
import { productRequest } from '../auth/authClient'
import { FormNotice } from '../auth/AuthViews'
import { notifyRefresh } from './notificationEvents'
import './notifications.css'
import './commitFeed.css'

type NotificationPage = components['schemas']['CommitNotificationPage']
type NotificationItem = components['schemas']['CommitNotificationItem']
type AiPreview = components['schemas']['CommitDigestAiPreview']
type AiSummary = components['schemas']['CommitDigestAiSummary']
type ImpactAckView = components['schemas']['ImpactAckView']

function attributionLabel(source: string): { label: string; linked: boolean } {
  if (source === 'owner_mapped') return { label: 'Chủ dự án xác nhận', linked: true }
  if (source === 'profile_link') return { label: 'Đã liên kết hồ sơ', linked: true }
  return { label: 'Chưa liên kết tài khoản', linked: false }
}

function getInitials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean)
  if (parts.length === 0) return '?'
  if (parts.length === 1) return (parts[0] ?? '?').slice(0, 2).toUpperCase()
  const first = parts[0]?.[0] ?? ''
  const last = parts[parts.length - 1]?.[0] ?? ''
  return `${first}${last}`.toUpperCase() || '?'
}

function avatarToneClass(seed: string): string {
  let hash = 0
  for (let i = 0; i < seed.length; i++) hash = (hash * 31 + seed.charCodeAt(i)) | 0
  const tones = ['is-emerald', 'is-sky', 'is-amber', 'is-violet', 'is-indigo']
  return tones[Math.abs(hash) % tones.length] ?? 'is-emerald'
}

function parseCommitType(message?: string | null): { type: string; cls: string } {
  const first = (message ?? '').split('\n')[0]?.trim() ?? ''
  if (/^merge\b/i.test(first)) return { type: 'merge', cls: 'is-merge' }
  const match = first.match(/^(feat|fix|docs|chore|refactor|test|perf|ci|build|style)(?:\([^)]*\))?:/i)
  if (match?.[1]) {
    const t = match[1].toLowerCase()
    if (t === 'feat') return { type: 'feat', cls: 'is-feat' }
    if (t === 'fix') return { type: 'fix', cls: 'is-fix' }
    if (t === 'docs') return { type: 'docs', cls: 'is-docs' }
    if (t === 'refactor') return { type: 'refactor', cls: 'is-refactor' }
    return { type: t, cls: 'is-chore' }
  }
  return { type: 'commit', cls: 'is-chore' }
}

function formatDateGroup(iso: string): string {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return 'Khác'
  const now = new Date()
  const startOfDay = (dt: Date) => new Date(dt.getFullYear(), dt.getMonth(), dt.getDate()).getTime()
  const diffDays = Math.round((startOfDay(now) - startOfDay(d)) / 86400000)
  const dateText = `${d.getDate()}/${d.getMonth() + 1}/${d.getFullYear()}`
  if (diffDays === 0) return `Hôm nay · ${dateText}`
  if (diffDays === 1) return `Hôm qua · ${dateText}`
  return dateText
}

function formatShortTime(iso: string): string {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return ''
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

function formatFullTime(iso: string): string {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString('vi-VN', { timeZoneName: 'short' })
}

function makeDigestIdempotencyKey(targetId: string): string {
  return `digest_${targetId.replace(/-/g, '').slice(0, 16)}_${Date.now()}`
}

export function CommitFeed({
  projectId,
  role,
  archived,
}: {
  projectId: string
  role: 'owner' | 'member'
  archived: boolean
}) {
  const [filter, setFilter] = useState<'all' | 'unread' | 'focus'>('all')
  const [items, setItems] = useState<NotificationItem[]>([])
  const [counts, setCounts] = useState<{ all: number; unread: number; focus: number } | null>(null)
  const [cursor, setCursor] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [refreshTick, setRefreshTick] = useState(0)

  // Template UI state
  const [searchQuery, setSearchQuery] = useState('')
  const [expandedCommits, setExpandedCommits] = useState<Set<string>>(() => new Set())
  const [expandedFiles, setExpandedFiles] = useState<Set<string>>(() => new Set())
  const [expandedAi, setExpandedAi] = useState<Set<string>>(() => new Set())
  const [copiedSha, setCopiedSha] = useState<string | null>(null)
  const [verifyingId, setVerifyingId] = useState<string | null>(null)
  const [justVerifiedId, setJustVerifiedId] = useState<string | null>(null)
  const [drawerItem, setDrawerItem] = useState<NotificationItem | null>(null)
  const [toast, setToast] = useState<string | null>(null)

  // Sliding segmented filter pill
  const filterBarRef = useRef<HTMLDivElement | null>(null)
  const [pillRect, setPillRect] = useState<{ left: number; width: number } | null>(null)
  const searchInputRef = useRef<HTMLInputElement | null>(null)
  const toastTimerRef = useRef<number | null>(null)

  // Shared AI digest opt-in preview modal state (Owner only)
  const [previewTarget, setPreviewTarget] = useState<NotificationItem | null>(null)
  const [preview, setPreview] = useState<AiPreview | null>(null)
  const [previewLoading, setPreviewLoading] = useState(false)
  const [agreed, setAgreed] = useState(false)
  const [aiGeneratingId, setAiGeneratingId] = useState<string | null>(null)
  const dialogRef = useRef<HTMLDialogElement>(null)

  function showToast(message: string) {
    setToast(message)
    if (toastTimerRef.current) window.clearTimeout(toastTimerRef.current)
    toastTimerRef.current = window.setTimeout(() => setToast(null), 2600)
  }

  useEffect(() => {
    return () => {
      if (toastTimerRef.current) window.clearTimeout(toastTimerRef.current)
    }
  }, [])

  useEffect(() => {
    let cancelled = false
    const qs = new URLSearchParams({ project_id: projectId, limit: '20' })
    if (filter === 'unread') qs.set('unread_only', 'true')
    if (filter === 'focus') qs.set('focus_only', 'true')
    productRequest<NotificationPage>(`/notifications?${qs.toString()}`)
      .then(page => {
        if (cancelled) return
        setItems(page.items)
        setCursor(page.next_cursor ?? null)
        setError('')
        if (filter === 'all') {
          setCounts({
            all: page.items.length,
            unread: page.items.filter(i => !i.read_at).length,
            focus: page.items.filter(i => Boolean(i.touches_my_scope)).length,
          })
        }
      })
      .catch(cause => {
        if (!cancelled) setError(cause instanceof Error ? cause.message : 'Chưa tải được nhật ký thay đổi.')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [projectId, filter, refreshTick])

  useEffect(() => {
    const onRefresh = () => setRefreshTick(v => v + 1)
    window.addEventListener('sr:notifications-refresh', onRefresh)
    return () => window.removeEventListener('sr:notifications-refresh', onRefresh)
  }, [])

  useEffect(() => {
    const dialog = dialogRef.current
    if (!dialog) return
    if (previewTarget) {
      if (!dialog.open) dialog.showModal()
    } else if (dialog.open) {
      dialog.close()
    }
  }, [previewTarget])

  // Position sliding filter pill cleanly on filter/count/resize changes
  useEffect(() => {
    const updatePill = () => {
      const bar = filterBarRef.current
      if (!bar) return
      const activeBtn = bar.querySelector<HTMLButtonElement>(`[data-cf-filter="${filter}"]`)
      if (!activeBtn) return
      setPillRect({ left: activeBtn.offsetLeft, width: activeBtn.offsetWidth })
    }
    const raf = window.requestAnimationFrame(updatePill)
    window.addEventListener('resize', updatePill)
    return () => {
      window.cancelAnimationFrame(raf)
      window.removeEventListener('resize', updatePill)
    }
  }, [filter, counts, items.length])

  // Keyboard shortcuts: '/' focuses search, 'Escape' closes drawer or clears search
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      const tag = (document.activeElement as HTMLElement | null)?.tagName ?? ''
      if (event.key === '/' && tag !== 'INPUT' && tag !== 'TEXTAREA' && tag !== 'SELECT') {
        event.preventDefault()
        searchInputRef.current?.focus()
      } else if (event.key === 'Escape') {
        if (drawerItem) {
          setDrawerItem(null)
        } else if (searchQuery) {
          setSearchQuery('')
        }
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [drawerItem, searchQuery])

  async function loadMore() {
    if (!cursor || loading) return
    setLoading(true)
    setError('')
    try {
      const qs = new URLSearchParams({ project_id: projectId, limit: '20', cursor })
      if (filter === 'unread') qs.set('unread_only', 'true')
      if (filter === 'focus') qs.set('focus_only', 'true')
      const page = await productRequest<NotificationPage>(`/notifications?${qs.toString()}`)
      setItems(prev => {
        const next = [...prev, ...page.items]
        if (filter === 'all') {
          setCounts({
            all: next.length,
            unread: next.filter(i => !i.read_at).length,
            focus: next.filter(i => Boolean(i.touches_my_scope)).length,
          })
        }
        return next
      })
      setCursor(page.next_cursor ?? null)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Chưa tải thêm được nhật ký.')
    } finally {
      setLoading(false)
    }
  }

  function changeFilter(next: 'all' | 'unread' | 'focus') {
    if (next === filter) return
    setLoading(true)
    setError('')
    setFilter(next)
  }

  async function markRead(id: string) {
    try {
      await productRequest(`/notifications/${id}/read`, 'POST', {})
      const now = new Date().toISOString()
      setItems(prev => {
        const next = prev.map(item => (item.id === id ? { ...item, read_at: now } : item))
        setCounts(c => (c ? { ...c, unread: Math.max(0, c.unread - 1) } : c))
        return filter === 'unread' ? next.filter(item => !item.read_at) : next
      })
      notifyRefresh()
      showToast('Đã đánh dấu đợt thay đổi là đã đọc')
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Chưa đánh dấu đã đọc được.')
    }
  }

  async function markAllRead() {
    const unreadInView = items.filter(i => !i.read_at).length
    if (unreadInView === 0 && (counts?.unread ?? 0) === 0) return
    try {
      await productRequest(`/notifications/read-all?project_id=${encodeURIComponent(projectId)}`, 'POST', {})
      const now = new Date().toISOString()
      setItems(prev => {
        const next = prev.map(item => ({ ...item, read_at: item.read_at ?? now }))
        return filter === 'unread' ? [] : next
      })
      setCounts(c => (c ? { ...c, unread: 0 } : c))
      notifyRefresh()
      showToast('Đã đánh dấu đã đọc toàn bộ nhật ký thay đổi')
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Chưa đánh dấu đã đọc tất cả được.')
    }
  }

  async function confirmMyScope(item: NotificationItem) {
    if (archived || verifyingId) return
    setVerifyingId(item.id)
    setError('')
    try {
      const ack = await productRequest<ImpactAckView>(
        `/projects/${projectId}/commits/${item.target_commit}/impact-ack`,
        'PUT',
        { status: 'verified_safe', note: '' },
      )
      setItems(prev =>
        prev.map(entry => {
          if (entry.id !== item.id) return entry
          const nextAffected = (entry.affected_members ?? []).map(member =>
            member.user_id === ack.user_id
              ? { ...member, ack_status: ack.status, ack_note: ack.note ?? '', ack_updated_at: ack.updated_at }
              : member,
          )
          return { ...entry, my_ack: ack, affected_members: nextAffected }
        }),
      )
      setJustVerifiedId(item.id)
      window.setTimeout(() => setJustVerifiedId(null), 500)
      notifyRefresh()
      showToast('✓ Đã xác nhận kiểm tra phạm vi và cập nhật trạng thái 2 chiều cho nhóm')
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Chưa gửi được xác nhận kiểm tra phạm vi.')
    } finally {
      setVerifyingId(null)
    }
  }

  async function openAiPreview(item: NotificationItem) {
    setPreviewTarget(item)
    setPreview(null)
    setAgreed(false)
    setPreviewLoading(true)
    setError('')
    try {
      const data = await productRequest<AiPreview>(
        `/projects/${projectId}/notifications/${item.id}/ai-preview`,
        'POST',
        {},
      )
      setPreview(data)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Chưa chuẩn bị được dữ liệu xem trước.')
      setPreviewTarget(null)
    } finally {
      setPreviewLoading(false)
    }
  }

  async function confirmAiSummary() {
    if (!previewTarget || !preview || !agreed || aiGeneratingId) return
    const targetId = previewTarget.id
    setAiGeneratingId(targetId)
    setPreviewTarget(null)
    setError('')
    try {
      const key = makeDigestIdempotencyKey(targetId)
      const saved = await productRequest<AiSummary>(
        `/projects/${projectId}/notifications/${targetId}/ai-summary`,
        'POST',
        {
          context_hash: preview.context_hash,
          allow_metadata_egress: true,
          allow_excerpt_egress: false,
          idempotency_key: key,
        },
      )
      setItems(prev =>
        prev.map(item => (item.id === targetId ? { ...item, ai_summary: saved } : item)),
      )
      setExpandedAi(prev => new Set(prev).add(targetId))
      setPreview(null)
      showToast('✨ Đã tạo và tự động lưu bản tóm tắt AI dùng chung cho cả nhóm')
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Chưa tạo được bản tóm tắt AI.')
    } finally {
      setAiGeneratingId(null)
    }
  }

  function toggleCardCommits(id: string) {
    setExpandedCommits(prev => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  function toggleCardFiles(id: string) {
    setExpandedFiles(prev => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  function toggleCardAi(id: string) {
    setExpandedAi(prev => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  async function handleCopySha(sha: string) {
    const short = sha.slice(0, 7)
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(short)
      }
    } catch {
      /* ignore clipboard permission block */
    }
    setCopiedSha(sha)
    showToast(`Đã sao chép mã commit ${short}`)
    window.setTimeout(() => {
      setCopiedSha(prev => (prev === sha ? null : prev))
    }, 1200)
  }

  const filteredItems = useMemo(() => {
    const q = searchQuery.trim().toLowerCase()
    if (!q) return items
    return items.filter(item => {
      const hay = [
        item.branch,
        item.target_commit,
        ...item.authors.map(a => `${a.display_name} ${a.github_login ?? ''}`),
        ...item.commits.map(c => `${c.sha} ${c.message ?? ''} ${c.author.display_name}`),
        ...(item.matched_watch_paths ?? []),
        ...(item.matched_impact_files ?? []),
        ...(item.summary.areas ?? []).map(a => a.area),
        ...(item.summary.top_symbols ?? []).map(s => s.name),
      ]
        .join(' ')
        .toLowerCase()
      return hay.includes(q)
    })
  }, [items, searchQuery])

  const groupedTimeline = useMemo(() => {
    const groups: Array<{ date: string; entries: NotificationItem[] }> = []
    for (const item of filteredItems) {
      const label = formatDateGroup(item.created_at)
      let bucket = groups.find(g => g.date === label)
      if (!bucket) {
        bucket = { date: label, entries: [] }
        groups.push(bucket)
      }
      bucket.entries.push(item)
    }
    return groups
  }, [filteredItems])

  const allCommitsExpanded =
    filteredItems.length > 0 && filteredItems.every(item => expandedCommits.has(item.id))

  function toggleAllCommits() {
    if (allCommitsExpanded) {
      setExpandedCommits(new Set())
    } else {
      setExpandedCommits(new Set(filteredItems.map(i => i.id)))
    }
  }

  const unreadCount = counts?.unread ?? items.filter(i => !i.read_at).length
  const focusCount = counts?.focus ?? items.filter(i => Boolean(i.touches_my_scope)).length
  const allCount = counts?.all ?? items.length

  const previewFiles = preview?.files ?? []
  const previewLimitations = preview?.limitations ?? []

  function buildExplorerLinks(item: NotificationItem) {
    const diffParams = new URLSearchParams({
      section: 'explorer',
      mode: 'dependencies',
      commit: item.target_commit,
    })
    if (item.base_commit) diffParams.set('base', item.base_commit)
    const scopedParams = new URLSearchParams(diffParams)
    scopedParams.set('scope_mode', 'mine')
    return {
      diffUrl: `/app/projects/${projectId}?${diffParams.toString()}`,
      scopedUrl: `/app/projects/${projectId}?${scopedParams.toString()}`,
    }
  }

  return (
    <section className="cf-shell" aria-label="Nhật ký thay đổi commit">
      {/* ==================== 1. SINGLE-ROW FEED TOOLBAR (52px) ==================== */}
      <div className="cf-toolbar">
        <div className="cf-filter-bar" ref={filterBarRef} role="group" aria-label="Lọc thông báo thay đổi">
          {pillRect && (
            <div
              className="cf-filter-pill"
              style={{
                width: `${pillRect.width}px`,
                transform: `translateX(${pillRect.left - 2}px)`,
              }}
              aria-hidden="true"
            />
          )}
          <button
            type="button"
            data-cf-filter="all"
            className={`cf-filter-btn${filter === 'all' ? ' is-active' : ''}`}
            aria-pressed={filter === 'all'}
            onClick={() => changeFilter('all')}
          >
            <span>Tất cả</span>
            <span className="cf-filter-cnt">{allCount}</span>
          </button>
          <button
            type="button"
            data-cf-filter="unread"
            className={`cf-filter-btn${filter === 'unread' ? ' is-active' : ''}`}
            aria-pressed={filter === 'unread'}
            onClick={() => changeFilter('unread')}
          >
            <span className="cf-dot is-emerald" aria-hidden="true" />
            <span>Chưa đọc</span>
            <span className="cf-filter-cnt is-emerald">{unreadCount}</span>
          </button>
          <button
            type="button"
            data-cf-filter="focus"
            className={`cf-filter-btn${filter === 'focus' ? ' is-active' : ''}`}
            aria-pressed={filter === 'focus'}
            onClick={() => changeFilter('focus')}
          >
            <span className="cf-dot is-amber" aria-hidden="true" />
            <span>Chạm vùng tôi</span>
            <span className="cf-filter-cnt is-amber">{focusCount}</span>
          </button>
        </div>

        <div className="cf-toolbar-right">
          <div className="cf-search-wrap">
            <svg
              className="cf-search-ico"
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
              className="cf-search-input"
              value={searchQuery}
              onChange={e => setSearchQuery(e.target.value)}
              placeholder="Tìm commit, PR, tác giả..."
              aria-label="Tìm commit, PR, tác giả"
            />
            {searchQuery ? (
              <button
                type="button"
                className="cf-search-clear"
                aria-label="Xóa tìm kiếm"
                onClick={() => setSearchQuery('')}
              >
                ✕
              </button>
            ) : (
              <kbd className="cf-search-kbd">/</kbd>
            )}
          </div>

          <button
            type="button"
            className="cf-tb-btn"
            disabled={filteredItems.length === 0}
            onClick={toggleAllCommits}
          >
            <svg
              width="14"
              height="14"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.9"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <path d="m7 15 5 5 5-5" />
              <path d="m7 9 5-5 5 5" />
            </svg>
            <span>{allCommitsExpanded ? 'Thu gọn commits' : 'Mở rộng commits'}</span>
          </button>

          <button
            type="button"
            className="cf-tb-btn"
            disabled={unreadCount === 0}
            onClick={() => void markAllRead()}
          >
            <svg
              className="cf-ico-emerald"
              width="14"
              height="14"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2.2"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <polyline points="20 6 9 17 4 12" />
            </svg>
            <span>Đánh dấu đã đọc hết</span>
          </button>
        </div>
      </div>

      {error && <FormNotice error>{error}</FormNotice>}
      {loading && items.length === 0 && (
        <div className="cf-loading-bar" role="status">
          <span className="cf-dot is-emerald cf-pulse" aria-hidden="true" />
          <span>Đang tải nhật ký thay đổi…</span>
        </div>
      )}

      {!loading && filteredItems.length === 0 && (
        <div className="cf-empty">
          <h3>{items.length === 0 ? 'Chưa có đợt thay đổi nào' : 'Không có đợt thay đổi nào phù hợp'}</h3>
          <p>
            {items.length > 0
              ? 'Thử đổi bộ lọc hoặc xóa từ khóa tìm kiếm.'
              : filter === 'focus'
                ? 'Chưa có đợt commit nào chạm vào các thư mục bạn đang theo dõi. Bạn có thể cấu hình vùng phụ trách trong tab Thành viên.'
                : 'Mỗi khi có commit mới được đồng bộ từ GitHub, thẻ thay đổi sẽ xuất hiện tại đây cho toàn bộ thành viên. Bạn có thể bấm “Kiểm tra cập nhật” ở thanh phía trên để đồng bộ ngay.'}
          </p>
        </div>
      )}

      {/* ==================== 2. TIMELINE GROUPS ==================== */}
      <div className="cf-timeline">
        {groupedTimeline.map(group => (
          <div className="cf-date-group" key={group.date}>
            <div className="cf-date-head">
              <span className="cf-date-dot" aria-hidden="true" />
              <h2>{group.date}</h2>
              <span className="cf-date-count">({group.entries.length})</span>
              <span className="cf-date-rule" aria-hidden="true" />
            </div>

            <div className="cf-date-rail-wrap">
              <span className="cf-date-rail" aria-hidden="true" />
              <div className="cf-card-stack">
                {group.entries.map(item => {
                  const isUnread = !item.read_at
                  const touchesScope = Boolean(item.touches_my_scope)
                  const matchedPaths = item.matched_watch_paths ?? []
                  const matchedFiles = item.matched_impact_files ?? []
                  const affectedMembers = item.affected_members ?? []
                  const hasScopeStrip = touchesScope || affectedMembers.length > 0

                  const hasPendingAck = affectedMembers.some(m => !m.ack_status) || (touchesScope && !item.my_ack)
                  const allVerified =
                    hasScopeStrip &&
                    !hasPendingAck &&
                    affectedMembers.every(m => m.ack_status === 'verified_safe') &&
                    (!touchesScope || item.my_ack?.status === 'verified_safe')
                  const canConfirmMyScope =
                    touchesScope && !archived && item.my_ack?.status !== 'verified_safe'

                  const isCommitsOpen = expandedCommits.has(item.id)
                  const isFilesOpen = expandedFiles.has(item.id)
                  const isAiLoading = aiGeneratingId === item.id
                  const ai = item.ai_summary
                  const isAiOpen = isAiLoading || (Boolean(ai) && expandedAi.has(item.id))

                  const changedFileCount = item.summary.changed_file_count ?? 0
                  const directImpactCount = item.summary.direct_impact_count ?? 0
                  const indirectImpactCount = item.summary.indirect_impact_count ?? 0
                  const addedLines = item.summary.total_added_lines
                  const removedLines = item.summary.total_removed_lines
                  const hasMetrics =
                    changedFileCount > 0 || directImpactCount > 0 || indirectImpactCount > 0

                  const headline =
                    (item.commits[0]?.message ?? '').split('\n')[0]?.trim() ||
                    `Đợt cập nhật ${item.target_commit.slice(0, 7)}`
                  const commitTotal = item.commit_count || item.commits.length
                  const authorNames = item.authors.map(a => a.display_name).join(', ')

                  let railTone = 'is-read'
                  if ((touchesScope && (hasPendingAck || isUnread)) || (hasScopeStrip && hasPendingAck)) {
                    railTone = 'is-amber'
                  } else if (isUnread) {
                    railTone = 'is-emerald'
                  }

                  const visibleScopes = matchedPaths.slice(0, 2)
                  const extraScopes = matchedPaths.slice(2)

                  return (
                    <article
                      key={item.id}
                      className={`cf-card${isUnread ? ' is-unread' : ' is-read'}`}
                    >
                      <span className={`cf-card-rail ${railTone}`} aria-hidden="true" />

                      {/* 1. COMPACT HEADER ROW */}
                      <div className="cf-card-head">
                        <div className="cf-authors-wrap">
                          <div className="cf-avatar-stack">
                            {item.authors.map((author, idx) => {
                              const attr = attributionLabel(author.attribution)
                              const tone = avatarToneClass(author.display_name || String(idx))
                              return (
                                <div
                                  className="cf-avatar-item"
                                  key={`${author.user_id ?? author.github_login ?? idx}`}
                                  style={{ zIndex: 10 - idx }}
                                >
                                  {author.avatar_url ? (
                                    <img
                                      className="cf-avatar-img"
                                      src={author.avatar_url}
                                      alt={author.display_name}
                                    />
                                  ) : (
                                    <span className={`cf-avatar-fallback ${tone}`} aria-hidden="true">
                                      {getInitials(author.display_name)}
                                    </span>
                                  )}
                                  <div className="cf-tooltip cf-avatar-tooltip" role="tooltip">
                                    <div className="cf-tooltip-name">{author.display_name}</div>
                                    <div className="cf-tooltip-meta">
                                      {author.github_login && <span>@{author.github_login}</span>}
                                      {author.github_login && <span className="cf-tooltip-sep">·</span>}
                                      <span className={attr.linked ? 'is-linked' : ''}>{attr.label}</span>
                                    </div>
                                  </div>
                                </div>
                              )
                            })}
                          </div>
                          <span className="cf-author-names">{authorNames}</span>
                          {isUnread && (
                            <span
                              className={`cf-dot ${touchesScope ? 'is-amber' : 'is-emerald'}`}
                              title="Chưa đọc"
                            />
                          )}
                        </div>

                        <div className="cf-head-right">
                          {touchesScope && (
                            <span className={`cf-scope-pill${allVerified ? ' is-verified' : ' is-alert'}`}>
                              {allVerified ? (
                                <>✓ Đã xác nhận vùng</>
                              ) : (
                                <>
                                  <span className="cf-dot is-amber cf-pulse" aria-hidden="true" />
                                  <span>
                                    Chạm vùng bạn ·{' '}
                                    {item.matched_reason === 'direct_change' ? 'Trực tiếp' : 'Lan truyền'}
                                  </span>
                                </>
                              )}
                            </span>
                          )}
                          <span className="cf-branch-pill">⑂ {item.branch}</span>
                          <div className="cf-time-wrap">
                            <time dateTime={item.created_at} className="cf-time-short">
                              {formatShortTime(item.created_at)}
                            </time>
                            <div className="cf-tooltip cf-time-tooltip" role="tooltip">
                              {formatFullTime(item.created_at)}
                            </div>
                          </div>
                        </div>
                      </div>

                      {/* 2. HEADLINE & SMART COMMIT COLLAPSE */}
                      <div className="cf-headline-row">
                        <h3 className="cf-headline">{headline}</h3>
                        <button
                          type="button"
                          className={`cf-commits-pill${isCommitsOpen ? ' is-open' : ''}`}
                          aria-expanded={isCommitsOpen}
                          onClick={() => toggleCardCommits(item.id)}
                        >
                          <span>{commitTotal} commits</span>
                          <svg
                            className={`cf-chev${isCommitsOpen ? ' is-rotated' : ''}`}
                            width="12"
                            height="12"
                            viewBox="0 0 24 24"
                            fill="none"
                            stroke="currentColor"
                            strokeWidth="2"
                            aria-hidden="true"
                          >
                            <path d="m6 9 6 6 6-6" />
                          </svg>
                        </button>
                      </div>

                      {/* EXPANDABLE COMMIT LIST */}
                      <div className={`cf-accordion${isCommitsOpen ? ' is-open' : ''}`}>
                        <div className="cf-accordion-inner">
                          <div className="cf-commit-list">
                            {item.commits.map(c => {
                              const badge = parseCommitType(c.message)
                              const shortSha = c.sha.slice(0, 7)
                              const isCopied = copiedSha === c.sha
                              return (
                                <div className="cf-commit-row" key={c.sha}>
                                  <div className="cf-commit-left">
                                    <button
                                      type="button"
                                      className={`cf-sha-btn${isCopied ? ' is-copied' : ''}`}
                                      title={`Bấm để sao chép SHA (${shortSha})`}
                                      onClick={() => void handleCopySha(c.sha)}
                                    >
                                      {isCopied ? '✓' : shortSha}
                                    </button>
                                    <span className={`cf-type-badge ${badge.cls}`}>{badge.type}</span>
                                    <span className="cf-commit-msg">
                                      {(c.message ?? '').split('\n')[0]?.trim() || 'Không có mô tả commit'}
                                    </span>
                                  </div>
                                  <span className="cf-commit-author">{c.author.display_name}</span>
                                </div>
                              )
                            })}
                          </div>
                        </div>
                      </div>

                      {/* 3. COMPACT SCOPE & 2-WAY VERIFICATION STRIP */}
                      {hasScopeStrip && (
                        <div className={`cf-scope-strip${allVerified ? ' is-verified' : ''}`}>
                          {(matchedPaths.length > 0 || matchedFiles.length > 0) && (
                            <div className="cf-scope-line1">
                              <div className="cf-scope-folders">
                                <span className="cf-scope-lbl">Phạm vi:</span>
                                {visibleScopes.map(sc => (
                                  <code className="cf-scope-chip" key={sc}>
                                    {sc}
                                  </code>
                                ))}
                                {extraScopes.length > 0 && (
                                  <span
                                    className="cf-scope-chip is-more"
                                    title={extraScopes.join(', ')}
                                  >
                                    +{extraScopes.length}
                                  </span>
                                )}
                              </div>
                              {matchedFiles.length > 0 && (
                                <button
                                  type="button"
                                  className={`cf-files-toggle${allVerified ? ' is-verified' : ''}`}
                                  aria-expanded={isFilesOpen}
                                  onClick={() => toggleCardFiles(item.id)}
                                >
                                  <span>{matchedFiles.length} file bị chạm</span>
                                  <svg
                                    className={`cf-chev${isFilesOpen ? ' is-rotated' : ''}`}
                                    width="12"
                                    height="12"
                                    viewBox="0 0 24 24"
                                    fill="none"
                                    stroke="currentColor"
                                    strokeWidth="2"
                                    aria-hidden="true"
                                  >
                                    <path d="m6 9 6 6 6-6" />
                                  </svg>
                                </button>
                              )}
                            </div>
                          )}

                          {matchedFiles.length > 0 && (
                            <div className={`cf-accordion${isFilesOpen ? ' is-open' : ''}`}>
                              <div className="cf-accordion-inner">
                                <div className="cf-touched-files">
                                  {matchedFiles.map(path => (
                                    <code className="cf-file-chip" key={path} title={path}>
                                      {path.split('/').pop() || path}
                                    </code>
                                  ))}
                                </div>
                              </div>
                            </div>
                          )}

                          {(affectedMembers.length > 0 || canConfirmMyScope) && (
                            <div className="cf-scope-line2">
                              <div className="cf-ver-list">
                                <span className="cf-ver-lbl">Xác nhận 2 chiều:</span>
                                {affectedMembers.map(member => {
                                  const isSafe = member.ack_status === 'verified_safe'
                                  const isIssue = member.ack_status === 'needs_discussion'
                                  const pop = justVerifiedId === item.id && isSafe
                                  const firstScope = member.matched_watch_paths?.[0]
                                  return (
                                    <span
                                      key={member.user_id}
                                      className={`cf-ver-chip${isSafe ? ' is-safe' : isIssue ? ' is-issue' : ' is-pending'}${pop ? ' is-pop' : ''}`}
                                      title={member.ack_note || undefined}
                                    >
                                      <span className="cf-ver-member">
                                        {member.github_login ? `@${member.github_login}` : member.display_name}
                                      </span>
                                      {firstScope && <code className="cf-ver-scope">{firstScope}</code>}
                                      <span
                                        className={`cf-ver-status${isSafe ? ' is-safe' : isIssue ? ' is-issue' : ' is-pending'}`}
                                      >
                                        {isSafe
                                          ? '✓ Đã xác nhận'
                                          : isIssue
                                            ? '⚠ Cần trao đổi'
                                            : '● Chờ kiểm tra'}
                                      </span>
                                    </span>
                                  )
                                })}
                              </div>

                              {canConfirmMyScope && (
                                <button
                                  type="button"
                                  className="cf-confirm-btn"
                                  disabled={verifyingId === item.id}
                                  onClick={() => void confirmMyScope(item)}
                                >
                                  {verifyingId === item.id ? 'Đang xác nhận…' : '✓ Xác nhận đã kiểm tra'}
                                </button>
                              )}
                            </div>
                          )}
                        </div>
                      )}

                      {/* 4. INLINE AI SUMMARY PANEL */}
                      <div className={`cf-accordion${isAiOpen ? ' is-open' : ''}`}>
                        <div className="cf-accordion-inner">
                          <div className="cf-ai-panel">
                            {isAiLoading ? (
                              <div className="cf-ai-skeleton">
                                <div className="cf-ai-skeleton-head">
                                  <span className="cf-dot is-emerald cf-pulse" aria-hidden="true" />
                                  <span>Đang tổng hợp {commitTotal} commit bằng AI…</span>
                                </div>
                                <div className="cf-shimmer-line is-wide" />
                                <div className="cf-shimmer-line is-med" />
                              </div>
                            ) : ai ? (
                              <>
                                <div className="cf-ai-head">
                                  <span className="cf-ai-title">
                                    <span>✨ Tóm tắt AI</span>
                                    <span className="cf-ai-meta">
                                      · {ai.provider} ({ai.model}) · Đã lưu cho nhóm
                                    </span>
                                  </span>
                                  <button
                                    type="button"
                                    className="cf-ai-collapse"
                                    onClick={() => toggleCardAi(item.id)}
                                  >
                                    Thu gọn
                                  </button>
                                </div>
                                {ai.headline && <p className="cf-ai-headline">{ai.headline}</p>}
                                {ai.what_changed.length > 0 && (
                                  <ul className="cf-ai-bullets">
                                    {ai.what_changed.map((line, i) => (
                                      <li key={`c-${i}`}>{line}</li>
                                    ))}
                                  </ul>
                                )}
                                {(ai.attention_areas?.length ?? 0) > 0 && (
                                  <div className="cf-ai-subblock">
                                    <strong>Khu vực cần chú ý</strong>
                                    <ul className="cf-ai-bullets">
                                      {(ai.attention_areas ?? []).map((line, i) => (
                                        <li key={`a-${i}`}>{line}</li>
                                      ))}
                                    </ul>
                                  </div>
                                )}
                                {(ai.suggested_checks?.length ?? 0) > 0 && (
                                  <div className="cf-ai-subblock">
                                    <strong>Gợi ý kiểm thử hồi quy</strong>
                                    <ul className="cf-ai-bullets">
                                      {(ai.suggested_checks ?? []).map((line, i) => (
                                        <li key={`k-${i}`}>{line}</li>
                                      ))}
                                    </ul>
                                  </div>
                                )}
                                {(ai.evidence_paths?.length ?? 0) > 0 && (
                                  <p className="cf-ai-footnote">
                                    Bằng chứng: {(ai.evidence_paths ?? []).join(', ')}
                                  </p>
                                )}
                                {(ai.limitations?.length ?? 0) > 0 && (
                                  <p className="cf-ai-footnote">
                                    Lưu ý: {(ai.limitations ?? []).join(' ')}
                                  </p>
                                )}
                              </>
                            ) : null}
                          </div>
                        </div>
                      </div>

                      {/* 5. UNIFIED COMPACT FOOTER ROW (~40px) */}
                      <div className="cf-card-footer">
                        <div className={`cf-metrics${hasMetrics ? '' : ' is-zero'}`}>
                          <span className="cf-metric-files">
                            {hasMetrics && (
                              <svg
                                width="13"
                                height="13"
                                viewBox="0 0 24 24"
                                fill="none"
                                stroke="currentColor"
                                strokeWidth="1.8"
                                aria-hidden="true"
                              >
                                <path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z" />
                                <polyline points="14 2 14 8 20 8" />
                              </svg>
                            )}
                            {changedFileCount} file
                          </span>
                          {!hasMetrics && <span className="cf-metric-sep">·</span>}
                          <span className={directImpactCount > 0 ? 'cf-metric-direct' : ''}>
                            {directImpactCount} trực tiếp
                          </span>
                          {!hasMetrics && <span className="cf-metric-sep">·</span>}
                          <span className={indirectImpactCount > 0 ? 'cf-metric-indirect' : ''}>
                            {indirectImpactCount} gián tiếp
                          </span>
                          {addedLines !== null && addedLines !== undefined && addedLines > 0 && (
                            <span className="cf-metric-add">+{addedLines}</span>
                          )}
                          {removedLines !== null && removedLines !== undefined && removedLines > 0 && (
                            <span className="cf-metric-del">-{removedLines}</span>
                          )}
                        </div>

                        <div className="cf-footer-actions">
                          {ai ? (
                            <button
                              type="button"
                              className="cf-act-btn is-ai-ready"
                              onClick={() => toggleCardAi(item.id)}
                            >
                              {isAiOpen ? '✨ Ẩn tóm tắt AI' : '✨ Đã có tóm tắt AI'}
                            </button>
                          ) : role === 'owner' && !archived ? (
                            <button
                              type="button"
                              className="cf-act-btn"
                              disabled={isAiLoading}
                              onClick={() => void openAiPreview(item)}
                            >
                              {isAiLoading ? 'Đang tóm tắt…' : '✨ Tóm tắt AI'}
                            </button>
                          ) : null}

                          <button
                            type="button"
                            className="cf-act-btn is-impact"
                            onClick={() => setDrawerItem(item)}
                          >
                            Soi ảnh hưởng →
                          </button>

                          {isUnread ? (
                            <button
                              type="button"
                              className="cf-act-btn"
                              onClick={() => void markRead(item.id)}
                            >
                              ✓ Đã đọc
                            </button>
                          ) : (
                            <span className="cf-read-done">Đã đọc</span>
                          )}
                        </div>
                      </div>
                    </article>
                  )
                })}
              </div>
            </div>
          </div>
        ))}
      </div>

      {cursor && (
        <div className="cf-load-more-wrap">
          <button
            type="button"
            className="cf-tb-btn"
            disabled={loading}
            onClick={() => void loadMore()}
          >
            {loading ? 'Đang tải thêm…' : 'Tải thêm nhật ký'}
          </button>
        </div>
      )}

      {/* ==================== 3. SLIDE-OVER QUICK IMPACT DRAWER ==================== */}
      <div
        className={`cf-drawer-overlay${drawerItem ? ' is-open' : ''}`}
        aria-hidden={!drawerItem}
        onClick={() => setDrawerItem(null)}
      >
        {drawerItem && (() => {
          const { diffUrl, scopedUrl } = buildExplorerLinks(drawerItem)
          const areas = drawerItem.summary.areas ?? []
          const symbols = drawerItem.summary.top_symbols ?? []
          const files = drawerItem.matched_impact_files ?? []
          const headline =
            (drawerItem.commits[0]?.message ?? '').split('\n')[0]?.trim() ||
            `Đợt cập nhật ${drawerItem.target_commit.slice(0, 7)}`
          return (
            <div
              className="cf-drawer-sheet"
              role="dialog"
              aria-modal="true"
              aria-label="Tóm tắt ảnh hưởng nhanh"
              onClick={e => e.stopPropagation()}
            >
              <div className="cf-drawer-head">
                <div className="cf-drawer-head-main">
                  <div className="cf-drawer-badges">
                    <span className="cf-branch-pill">⑂ {drawerItem.branch}</span>
                    <span className="cf-drawer-time">{formatFullTime(drawerItem.created_at)}</span>
                  </div>
                  <h3>{headline}</h3>
                  <p>
                    {drawerItem.authors
                      .map(a => `${a.display_name}${a.github_login ? ` (@${a.github_login})` : ''}`)
                      .join(' · ')}
                  </p>
                </div>
                <button
                  type="button"
                  className="cf-drawer-close"
                  title="Đóng (Esc)"
                  aria-label="Đóng"
                  onClick={() => setDrawerItem(null)}
                >
                  ✕
                </button>
              </div>

              <div className="cf-drawer-body">
                <div className="cf-drawer-kpis">
                  <div className="cf-drawer-kpi">
                    <span>File thay đổi</span>
                    <strong>{drawerItem.summary.changed_file_count ?? 0}</strong>
                  </div>
                  <div className="cf-drawer-kpi">
                    <span>Ảnh hưởng trực tiếp</span>
                    <strong className={(drawerItem.summary.direct_impact_count ?? 0) > 0 ? 'is-amber' : ''}>
                      {drawerItem.summary.direct_impact_count ?? 0}
                    </strong>
                  </div>
                  <div className="cf-drawer-kpi">
                    <span>Ảnh hưởng gián tiếp</span>
                    <strong>{drawerItem.summary.indirect_impact_count ?? 0}</strong>
                  </div>
                </div>

                {areas.length > 0 && (
                  <div className="cf-drawer-sec">
                    <h4>Khu vực chịu ảnh hưởng ({areas.length})</h4>
                    <div className="cf-drawer-modules">
                      {areas.map(area => (
                        <div className="cf-drawer-mod" key={area.area}>
                          <code>{area.area}</code>
                          <span>{area.file_count} file</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {symbols.length > 0 && (
                  <div className="cf-drawer-sec">
                    <h4>Hàm &amp; lớp thay đổi nổi bật ({symbols.length})</h4>
                    <div className="cf-drawer-chips">
                      {symbols.slice(0, 12).map((sym, idx) => (
                        <span className="cf-file-chip" key={`${sym.path}:${sym.name}:${idx}`}>
                          <code>{sym.name}</code> ({sym.kind})
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                {files.length > 0 && (
                  <div className="cf-drawer-sec">
                    <h4>Danh sách tệp chạm vùng ({files.length})</h4>
                    <div className="cf-drawer-chips">
                      {files.map(f => (
                        <code className="cf-file-chip" key={f}>
                          {f}
                        </code>
                      ))}
                    </div>
                  </div>
                )}

                <div className="cf-drawer-sec">
                  <h4>Commits trong đợt ({drawerItem.commits.length})</h4>
                  <div className="cf-commit-list">
                    {drawerItem.commits.map(c => (
                      <div className="cf-commit-row" key={c.sha}>
                        <div className="cf-commit-left">
                          <code className="cf-drawer-sha">{c.sha.slice(0, 7)}</code>
                          <span className="cf-commit-msg">
                            {(c.message ?? '').split('\n')[0]?.trim() || 'Không có mô tả commit'}
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>

              <div className="cf-drawer-footer">
                <button type="button" className="cf-tb-btn" onClick={() => setDrawerItem(null)}>
                  Đóng
                </button>
                <div className="cf-drawer-footer-ctas">
                  {drawerItem.touches_my_scope && (
                    <Link
                      className="cf-drawer-link-subtle"
                      to={scopedUrl}
                      onClick={() => setDrawerItem(null)}
                    >
                      🎯 Vùng của tôi
                    </Link>
                  )}
                  <Link
                    className="cf-drawer-link-primary"
                    to={diffUrl}
                    onClick={() => setDrawerItem(null)}
                  >
                    Mở sơ đồ ảnh hưởng đầy đủ →
                  </Link>
                </div>
              </div>
            </div>
          )
        })()}
      </div>

      {/* ==================== 4. AI OPT-IN CONSENT DIALOG ==================== */}
      <dialog
        ref={dialogRef}
        className="commit-ai-consent-dialog"
        aria-label="Xác nhận gửi tóm tắt cấu trúc cho AI"
        onCancel={e => {
          e.preventDefault()
          if (!aiGeneratingId) setPreviewTarget(null)
        }}
      >
        <h2 style={{ marginTop: 0 }}>Tạo &amp; tự động lưu bản tóm tắt AI dùng chung</h2>
        {previewLoading && <p role="status">Đang chuẩn bị dữ liệu xem trước…</p>}
        {preview && (
          <div style={{ display: 'grid', gap: 12 }}>
            <p style={{ margin: 0, fontSize: 14 }}>
              Nhà cung cấp: <strong>{preview.provider}</strong> ({preview.model}) · Dung lượng gói metadata:{' '}
              <strong>{preview.bytes} byte</strong>.
            </p>
            <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13 }}>
              {previewLimitations.map((line, i) => (
                <li key={i}>{line}</li>
              ))}
            </ul>
            {previewFiles.length > 0 && (
              <div>
                <p className="muted" style={{ margin: '0 0 6px', fontSize: 12 }}>
                  Danh sách đường dẫn trong gói tóm tắt ({previewFiles.length} file):
                </p>
                <div className="commit-ai-consent-files">
                  {previewFiles.map(file => (
                    <div key={file}>
                      <code>{file}</code>
                    </div>
                  ))}
                </div>
              </div>
            )}
            <label className="checkbox-label">
              <input
                type="checkbox"
                checked={agreed}
                disabled={Boolean(aiGeneratingId)}
                onChange={e => setAgreed(e.target.checked)}
              />
              <span>
                Tôi đồng ý gửi tóm tắt cấu trúc ở trên (không gửi toàn bộ mã nguồn) tới {preview.provider} và tự động lưu kết quả cho thành viên dự án.
              </span>
            </label>
            <div className="dialog-actions">
              <button
                type="button"
                className="primary-button"
                disabled={!agreed || Boolean(aiGeneratingId)}
                onClick={() => void confirmAiSummary()}
              >
                {aiGeneratingId ? 'Đang tạo và tự động lưu…' : 'Tạo & tự động lưu bản tóm tắt'}
              </button>
              <button
                type="button"
                disabled={Boolean(aiGeneratingId)}
                onClick={() => setPreviewTarget(null)}
              >
                Hủy
              </button>
            </div>
          </div>
        )}
      </dialog>

      {/* ==================== 5. TOAST ==================== */}
      {toast && (
        <div className="cf-toast" role="status" aria-live="polite">
          <span className="cf-dot is-emerald" aria-hidden="true" />
          <span>{toast}</span>
        </div>
      )}
    </section>
  )
}
