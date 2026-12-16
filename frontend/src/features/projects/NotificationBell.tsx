import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import type { components } from '../../types/generated'
import { productRequest } from '../auth/authClient'
import { useAuth } from '../auth/authContext'
import { FormNotice } from '../auth/AuthViews'
import { notifyRefresh } from './notificationEvents'
import './notifications.css'

type UnreadCount = components['schemas']['UnreadCountView']
type PendingInvite = components['schemas']['PendingInviteView']
type NotificationPage = components['schemas']['CommitNotificationPage']
type NotificationItem = components['schemas']['CommitNotificationItem']
type InviteAcceptResult = components['schemas']['InviteAcceptResult']

function attributionText(source: string): string {
  if (source === 'owner_mapped') return 'Chủ dự án xác nhận'
  if (source === 'profile_link') return 'Theo hồ sơ'
  return 'Chưa liên kết'
}

export function NotificationBell() {
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const [counts, setCounts] = useState<UnreadCount>({
    schema_version: '1.0.0',
    unread_notifications: 0,
    pending_invites: 0,
    total_badge: 0,
    focus_unread: 0,
  })
  const [invites, setInvites] = useState<PendingInvite[]>([])
  const [items, setItems] = useState<NotificationItem[]>([])
  const [bellTab, setBellTab] = useState<'all' | 'focus'>('all')
  const [loading, setLoading] = useState(false)
  const [busyId, setBusyId] = useState('')
  const [error, setError] = useState('')
  const [tick, setTick] = useState(0)
  const wrapRef = useRef<HTMLDivElement>(null)
  const btnRef = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    let cancelled = false
    const fetchCounts = () => {
      // Passive header badge poll: never tears down an active session on transient/isolated 401/503.
      fetch('/api/v1/notifications/unread-count', {
        credentials: 'same-origin',
        cache: 'no-store',
        signal: AbortSignal.timeout(8000),
      })
        .then(res => {
          if (res.status === 401) {
            window.dispatchEvent(new Event('sr:session-expired'))
            return null
          }
          return res.ok ? res.json() : null
        })
        .then((data: UnreadCount | null) => {
          if (!cancelled && data && typeof data.total_badge === 'number') setCounts(data)
        })
        .catch(() => undefined)
    }
    fetchCounts()
    const timer = window.setInterval(() => {
      if (document.visibilityState === 'visible') fetchCounts()
    }, 45000)
    const onRefresh = () => {
      fetchCounts()
      setTick(v => v + 1)
    }
    window.addEventListener('sr:notifications-refresh', onRefresh)
    return () => {
      cancelled = true
      window.clearInterval(timer)
      window.removeEventListener('sr:notifications-refresh', onRefresh)
    }
  }, [])

  useEffect(() => {
    if (!open) return
    let cancelled = false
    Promise.all([
      productRequest<PendingInvite[]>('/invites/pending'),
      productRequest<NotificationPage>('/notifications?limit=10'),
      productRequest<UnreadCount>('/notifications/unread-count'),
    ])
      .then(([invList, notifPage, cnt]) => {
        if (cancelled) return
        setInvites(invList)
        setItems(notifPage.items)
        setCounts(cnt)
        setError('')
      })
      .catch(cause => {
        if (!cancelled) setError(cause instanceof Error ? cause.message : 'Chưa tải được thông báo.')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setOpen(false)
        btnRef.current?.focus()
      }
    }
    const onClickOutside = (e: MouseEvent) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target as Node)) {
        setOpen(false)
      }
    }
    window.addEventListener('keydown', onKey)
    document.addEventListener('mousedown', onClickOutside)
    return () => {
      cancelled = true
      window.removeEventListener('keydown', onKey)
      document.removeEventListener('mousedown', onClickOutside)
    }
  }, [open, tick])

  function toggleOpen() {
    setOpen(prev => {
      const next = !prev
      if (next) {
        setLoading(true)
        setError('')
      }
      return next
    })
  }

  async function acceptPendingInvite(invite: PendingInvite) {
    setBusyId(invite.id)
    setError('')
    try {
      const res = await productRequest<InviteAcceptResult>('/invites/accept', 'POST', {
        invite_id: invite.id,
      })
      setOpen(false)
      notifyRefresh()
      navigate(`/app/projects/${res.project_id}?section=updates`)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Chưa chấp nhận được lời mời.')
    } finally {
      setBusyId('')
    }
  }

  async function openNotification(item: NotificationItem, jumpToDiff = false, scopedMine = false) {
    if (!item.read_at) {
      try {
        await productRequest(`/notifications/${item.id}/read`, 'POST', {})
      } catch {
        // Still allow navigation even if mark-read fails transiently
      }
      notifyRefresh()
    }
    setOpen(false)
    if (jumpToDiff) {
      const qs = new URLSearchParams({
        section: 'explorer',
        mode: 'dependencies',
        commit: item.target_commit,
      })
      if (item.base_commit) qs.set('base', item.base_commit)
      if (scopedMine) qs.set('scope_mode', 'mine')
      navigate(`/app/projects/${item.project_id}?${qs.toString()}`)
    } else {
      navigate(`/app/projects/${item.project_id}?section=updates`)
    }
  }

  async function markAllRead() {
    setBusyId('all')
    setError('')
    try {
      await productRequest('/notifications/read-all', 'POST', {})
      notifyRefresh()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Chưa đánh dấu đã đọc được.')
    } finally {
      setBusyId('')
    }
  }

  return (
    <div className="notif-bell-wrap" ref={wrapRef}>
      <button
        ref={btnRef}
        type="button"
        className="notif-bell-btn"
        aria-label={counts.total_badge > 0 ? `Thông báo (${counts.total_badge} chưa đọc)` : 'Thông báo'}
        aria-expanded={open}
        aria-haspopup="dialog"
        onClick={toggleOpen}
      >
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9" />
          <path d="M13.73 21a2 2 0 0 1-3.46 0" />
        </svg>
        {counts.total_badge > 0 && (
          <span className="notif-bell-badge" aria-hidden="true">
            {counts.total_badge > 99 ? '99+' : counts.total_badge}
          </span>
        )}
      </button>

      {open && (
        <section className="notif-popover" role="dialog" aria-label="Trung tâm thông báo dự án">
          <div className="notif-popover-head">
            <h2>Thông báo</h2>
            {counts.unread_notifications > 0 && (
              <button type="button" disabled={busyId === 'all'} onClick={() => void markAllRead()}>
                Đánh dấu đã đọc hết
              </button>
            )}
          </div>

          {error && <FormNotice error>{error}</FormNotice>}
          {loading && !items.length && !invites.length && <p role="status">Đang tải thông báo…</p>}

          {invites.length > 0 && (
            <>
              <p className="notif-section-title">Lời mời tham gia dự án ({invites.length})</p>
              {invites.map(inv => (
                <div className="notif-invite-card" key={inv.id}>
                  <strong>{inv.project_title}</strong>
                  <p>
                    Được mời bởi {inv.owner_display_name} · {inv.repository_url.replace('https://github.com/', '')}
                  </p>
                  <div className="notif-item-actions">
                    <button
                      type="button"
                      className="primary-button"
                      disabled={busyId === inv.id}
                      onClick={() => void acceptPendingInvite(inv)}
                    >
                      {busyId === inv.id ? 'Đang tham gia…' : 'Chấp nhận lời mời'}
                    </button>
                  </div>
                </div>
              ))}
            </>
          )}

          <div className="notif-popover-subhead">
            <p className="notif-section-title">Thay đổi commit gần đây</p>
            {items.some(i => i.touches_my_scope) && (
              <div className="notif-filter-pills" role="group" aria-label="Lọc thông báo">
                <button
                  type="button"
                  aria-pressed={bellTab === 'focus'}
                  onClick={() => setBellTab('focus')}
                >
                  Chạm vùng tôi ({items.filter(i => i.touches_my_scope).length})
                </button>
                <button
                  type="button"
                  aria-pressed={bellTab === 'all'}
                  onClick={() => setBellTab('all')}
                >
                  Tất cả ({items.length})
                </button>
              </div>
            )}
          </div>
          {!loading && items.length === 0 && (
            <p className="muted" style={{ margin: 0, fontSize: 13 }}>
              Chưa có thông báo commit mới. Mở một dự án → tab Nhật ký thay đổi để cập nhật từ commit gần nhất.
            </p>
          )}
          {items.length > 0 && (
            <ul className="notif-list">
              {(bellTab === 'focus' ? items.filter(i => i.touches_my_scope) : items).map(item => {
                const leadAuthor = item.authors[0]
                const leadCommit = item.commits[0]
                const fileCount = item.summary.changed_file_count ?? 0
                const matchedScopes = item.matched_watch_paths ?? []
                const matchedFiles = item.matched_impact_files ?? []
                return (
                  <li
                    key={item.id}
                    className={`notif-item${item.read_at ? '' : ' is-unread'}${item.touches_my_scope ? ' is-focus' : ''}`}
                  >
                    <div className="notif-item-head">
                      <span>
                        <strong>{item.project_title}</strong> · {item.branch}
                      </span>
                      <time dateTime={item.created_at}>
                        {new Date(item.created_at).toLocaleString('vi-VN', {
                          hour: '2-digit',
                          minute: '2-digit',
                          day: '2-digit',
                          month: '2-digit',
                        })}
                      </time>
                    </div>
                    <div className="notif-item-title">
                      {leadCommit?.message || `${item.commit_count} commit mới (${item.target_commit.slice(0, 8)})`}
                    </div>
                    <div className="notif-item-meta">
                      {leadAuthor && (
                        <span>
                          {leadAuthor.display_name}
                          {leadAuthor.github_login ? ` (@${leadAuthor.github_login})` : ''} · {attributionText(leadAuthor.attribution)}
                        </span>
                      )}
                      {fileCount > 0 && <span>· {fileCount} file</span>}
                      {item.touches_my_scope && (
                        <span className="focus-badge">
                          Chạm vùng bạn phụ trách
                          {item.matched_strength === 'high' ? ' · Ưu tiên cao' : ''}
                        </span>
                      )}
                      {item.my_ack && (
                        <span className={`ack-pill ${item.my_ack.status === 'verified_safe' ? 'is-safe' : 'is-issue'}`}>
                          {item.my_ack.status === 'verified_safe' ? '✓ Đã xác nhận an toàn' : '⚠ Cần trao đổi lại'}
                        </span>
                      )}
                    </div>
                    {item.touches_my_scope && (matchedScopes.length > 0 || matchedFiles.length > 0 || (item.cross_service_reasons?.length ?? 0) > 0) && (
                      <div className="notif-scope-detail">
                        {matchedScopes.length > 0 && (
                          <span>
                            Vùng bị chạm: <code>{matchedScopes.slice(0, 2).join(', ')}</code>
                          </span>
                        )}
                        {matchedFiles.length > 0 && (
                          <span>
                            {' · '}File: <code>{matchedFiles.slice(0, 2).map(p => p.split('/').pop()).join(', ')}</code>
                            {matchedFiles.length > 2 ? ` (+${matchedFiles.length - 2})` : ''}
                          </span>
                        )}
                        {(item.cross_service_reasons?.length ?? 0) > 0 && (
                          <span> · {item.cross_service_reasons![0]}</span>
                        )}
                      </div>
                    )}
                    <div className="notif-item-actions">
                      {item.touches_my_scope ? (
                        <button
                          type="button"
                          className="primary-button"
                          onClick={() => void openNotification(item, true, true)}
                        >
                          Kiểm tra ảnh hưởng ngay →
                        </button>
                      ) : (
                        <button type="button" onClick={() => void openNotification(item, true, false)}>
                          Xem diff &amp; sơ đồ →
                        </button>
                      )}
                      <button type="button" onClick={() => void openNotification(item, false)}>
                        Xem nhật ký
                      </button>
                    </div>
                  </li>
                )
              })}
            </ul>
          )}
        </section>
      )}
    </div>
  )
}

export function InviteAcceptPage() {
  const { state, refresh } = useAuth()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const [token] = useState(() => (params.get('token') ?? '').trim())
  const user = state.kind === 'user' ? state.user : null
  const [githubDraft, setGithubDraft] = useState<string | null>(null)
  const githubProfile = githubDraft ?? user?.github_login ?? ''
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (params.has('token')) {
      const next = new URLSearchParams(params)
      next.delete('token')
      const search = next.toString()
      window.history.replaceState(
        window.history.state,
        '',
        window.location.pathname + (search ? `?${search}` : ''),
      )
    }
  }, [params])

  async function accept(event: React.FormEvent) {
    event.preventDefault()
    if (!token) {
      setError('Thiếu mã lời mời trong liên kết.')
      return
    }
    setBusy(true)
    setError('')
    try {
      const payload: Record<string, string> = { token }
      if (githubProfile.trim()) payload.github_profile = githubProfile.trim()
      const result = await productRequest<InviteAcceptResult>('/invites/accept', 'POST', payload)
      await refresh()
      notifyRefresh()
      navigate(`/app/projects/${result.project_id}?section=updates`, { replace: true })
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Chưa chấp nhận được lời mời.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="auth-card invite-accept-card">
      <p className="eyebrow">CỘNG TÁC DỰ ÁN</p>
      <h1>Tham gia dự án</h1>
      {!token ? (
        <>
          <FormNotice error>Liên kết lời mời không hợp lệ hoặc bị thiếu mã xác nhận.</FormNotice>
          <Link className="secondary-action" to="/app/projects">
            Về danh sách dự án
          </Link>
        </>
      ) : (
        <form onSubmit={event => void accept(event)} style={{ display: 'grid', gap: 14 }} aria-busy={busy}>
          <p className="muted" style={{ margin: 0 }}>
            Sau khi tham gia, bạn sẽ xem được kiến trúc, cấu trúc, thay đổi &amp; ảnh hưởng tĩnh, nhật ký commit và nhận thông báo ngay trong ứng dụng.
          </p>
          {error && <FormNotice error>{error}</FormNotice>}
          <div className="field">
            <label htmlFor="accept-github">Tài khoản GitHub của bạn (không bắt buộc)</label>
            <input
              id="accept-github"
              value={githubProfile}
              onChange={e => setGithubDraft(e.target.value)}
              placeholder="https://github.com/username hoặc username"
              maxLength={200}
              disabled={busy}
            />
            <p className="field-hint">
              Giúp đồng đội biết commit nào trên GitHub là do bạn đẩy lên (liên kết theo hồ sơ, chưa xác thực OAuth).
            </p>
          </div>
          <div className="dialog-actions">
            <button type="submit" className="primary-button" disabled={busy}>
              {busy ? 'Đang tham gia…' : 'Xác nhận tham gia dự án'}
            </button>
            <Link className="secondary-action" to="/app/projects">
              Hủy
            </Link>
          </div>
        </form>
      )}
    </section>
  )
}
