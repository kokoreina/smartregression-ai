import { useEffect, useMemo, useRef, useState } from 'react'
import type { components } from '../../types/generated'
import { productRequest } from '../auth/authClient'
import { useAuth } from '../auth/authContext'
import { FormNotice } from '../auth/AuthViews'
import { ConfirmDialog } from '../../components/ConfirmDialog'
import { notifyRefresh } from './notificationEvents'
import './notifications.css'

type MemberList = components['schemas']['ProjectMemberList']
type Member = components['schemas']['ProjectMember']
type Invite = components['schemas']['ProjectInvite']
type InviteCreated = components['schemas']['ProjectInviteCreated']
type WatchPaths = components['schemas']['MemberWatchPathsUpdate']
type WatchScopeOptions = components['schemas']['WatchScopeOptionsView']
type WatchScopeOption = components['schemas']['WatchScopeOption']

const MAX_WATCH_PATHS = 20

function sourceLabel(source: Member['github_source']): { text: string; cls: string } {
  if (source === 'owner_mapped') return { text: 'Chủ dự án xác nhận', cls: 'is-mapped' }
  if (source === 'profile_link') return { text: 'Theo hồ sơ', cls: 'is-profile' }
  return { text: 'Chưa liên kết', cls: '' }
}

export function ProjectMembers({
  projectId,
  role,
  archived,
  onLeft,
}: {
  projectId: string
  role: 'owner' | 'member'
  archived: boolean
  onLeft?: () => void
}) {
  const { state } = useAuth()
  const me = state.kind === 'user' ? state.user : null
  const [members, setMembers] = useState<Member[]>([])
  const [invites, setInvites] = useState<Invite[]>([])
  const [selectedPaths, setSelectedPaths] = useState<string[]>([])
  const [scopeOptions, setScopeOptions] = useState<WatchScopeOption[]>([])
  const [optionsLoading, setOptionsLoading] = useState(true)
  const [dropdownOpen, setDropdownOpen] = useState(false)
  const [scopeQuery, setScopeQuery] = useState('')
  const [customPath, setCustomPath] = useState('')
  const [inviteEmail, setInviteEmail] = useState('')
  const [createdInvite, setCreatedInvite] = useState<InviteCreated | null>(null)
  const [copied, setCopied] = useState(false)
  const [editingMemberId, setEditingMemberId] = useState<string | null>(null)
  const [editingGithub, setEditingGithub] = useState('')
  const [removing, setRemoving] = useState<Member | null>(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [refreshTick, setRefreshTick] = useState(0)
  const dropdownRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    let cancelled = false
    Promise.all([
      productRequest<MemberList>(`/projects/${projectId}/members`),
      role === 'owner' ? productRequest<Invite[]>(`/projects/${projectId}/invites`) : Promise.resolve<Invite[]>([]),
    ])
      .then(([list, inv]) => {
        if (cancelled) return
        setMembers(list.items)
        const mine = list.items.find(m => m.user_id === me?.id)
        if (mine) setSelectedPaths(mine.watch_paths ?? [])
        if (role === 'owner') setInvites(inv)
        setError('')
      })
      .catch(cause => {
        if (!cancelled) setError(cause instanceof Error ? cause.message : 'Chưa tải được danh sách thành viên.')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [projectId, role, me?.id, refreshTick])

  useEffect(() => {
    let cancelled = false
    productRequest<WatchScopeOptions>(`/projects/${projectId}/members/watch-options`)
      .then(data => {
        if (!cancelled) setScopeOptions(data.options ?? [])
      })
      .catch(() => {
        if (!cancelled) setScopeOptions([])
      })
      .finally(() => {
        if (!cancelled) setOptionsLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [projectId])

  useEffect(() => {
    if (!dropdownOpen) return
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setDropdownOpen(false)
    }
    const onClickOutside = (event: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setDropdownOpen(false)
      }
    }
    window.addEventListener('keydown', onKey)
    document.addEventListener('click', onClickOutside)
    return () => {
      window.removeEventListener('keydown', onKey)
      document.removeEventListener('click', onClickOutside)
    }
  }, [dropdownOpen])

  const groupedOptions = useMemo(() => {
    const query = scopeQuery.trim().toLowerCase()
    const filtered = query
      ? scopeOptions.filter(
          item => item.path.toLowerCase().includes(query) || item.group.toLowerCase().includes(query),
        )
      : scopeOptions
    const map = new Map<string, WatchScopeOption[]>()
    for (const item of filtered) {
      const list = map.get(item.group) ?? []
      list.push(item)
      map.set(item.group, list)
    }
    return [...map.entries()]
  }, [scopeOptions, scopeQuery])

  function togglePath(path: string) {
    setSelectedPaths(prev => {
      if (prev.includes(path)) return prev.filter(item => item !== path)
      if (prev.length >= MAX_WATCH_PATHS) return prev
      return [...prev, path]
    })
  }

  function addCustomPath() {
    const cleaned = customPath.trim().replace(/\\/g, '/').replace(/^\.\//, '').replace(/\/+$/, '')
    if (!cleaned) return
    if (selectedPaths.includes(cleaned)) {
      setCustomPath('')
      return
    }
    if (selectedPaths.length >= MAX_WATCH_PATHS) {
      setError(`Tối đa ${MAX_WATCH_PATHS} đường dẫn theo dõi cho mỗi dự án.`)
      return
    }
    setSelectedPaths(prev => [...prev, cleaned])
    setCustomPath('')
    setError('')
  }

  async function saveWatchPaths(event: React.FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const saved = await productRequest<WatchPaths>(
        `/projects/${projectId}/members/me/watch-paths`,
        'PUT',
        { paths: selectedPaths },
      )
      setSelectedPaths(saved.paths ?? [])
      setDropdownOpen(false)
      setNotice('Đã lưu vùng thư mục bạn phụ trách. Các commit chạm vùng này sẽ được làm nổi bật.')
      setRefreshTick(v => v + 1)
      notifyRefresh()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Chưa lưu được vùng phụ trách.')
    } finally {
      setBusy(false)
    }
  }

  async function createInvite(event: React.FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError('')
    setNotice('')
    setCopied(false)
    try {
      const body = inviteEmail.trim() ? { invited_email: inviteEmail.trim() } : {}
      const created = await productRequest<InviteCreated>(`/projects/${projectId}/invites`, 'POST', body)
      setCreatedInvite(created)
      setInviteEmail('')
      setNotice(
        created.invite.invited_email
          ? `Đã tạo lời mời cho ${created.invite.invited_email}. Người nhận cũng sẽ thấy lời mời trong chuông Thông báo.`
          : 'Đã tạo liên kết mời có hiệu lực 7 ngày. Hãy sao chép và gửi cho thành viên.',
      )
      setRefreshTick(v => v + 1)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Chưa tạo được lời mời.')
    } finally {
      setBusy(false)
    }
  }

  async function revokeInvite(inviteId: string) {
    setBusy(true)
    setError('')
    try {
      await productRequest(`/projects/${projectId}/invites/${inviteId}`, 'DELETE')
      setNotice('Đã thu hồi lời mời.')
      setRefreshTick(v => v + 1)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Chưa thu hồi được lời mời.')
    } finally {
      setBusy(false)
    }
  }

  async function saveMemberGithub(memberId: string) {
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const updated = await productRequest<MemberList>(
        `/projects/${projectId}/members/${memberId}`,
        'PATCH',
        { github_profile: editingGithub.trim() },
      )
      setMembers(updated.items)
      setEditingMemberId(null)
      setEditingGithub('')
      setNotice('Đã cập nhật ánh xạ GitHub cho thành viên.')
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Chưa cập nhật được GitHub thành viên.')
    } finally {
      setBusy(false)
    }
  }

  async function confirmRemove(target: Member) {
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await productRequest(`/projects/${projectId}/members/${target.user_id}`, 'DELETE')
      notifyRefresh()
      if (target.user_id === me?.id) {
        onLeft?.()
        return
      }
      setNotice(`Đã gỡ ${target.display_name} khỏi dự án.`)
      setRefreshTick(v => v + 1)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Chưa thể gỡ thành viên.')
    } finally {
      setBusy(false)
    }
  }

  const shareableUrl = createdInvite ? `${window.location.origin}${createdInvite.invite_path}` : ''

  async function copyLink() {
    if (!shareableUrl) return
    try {
      await navigator.clipboard.writeText(shareableUrl)
      setCopied(true)
    } catch {
      setCopied(false)
    }
  }

  return (
    <section className="members-grid" aria-label="Thành viên và vùng phụ trách">
      {error && <FormNotice error>{error}</FormNotice>}
      {notice && <FormNotice>{notice}</FormNotice>}

      <form className="auth-card members-card" onSubmit={event => void saveWatchPaths(event)} aria-busy={busy}>
        <div className="watch-card-head">
          <h2>Vùng thư mục tôi phụ trách</h2>
          <span className="watch-count-badge">
            {selectedPaths.length}/{MAX_WATCH_PATHS} mục đã chọn
          </span>
        </div>
        <p className="muted" style={{ margin: 0, fontSize: 13 }}>
          Chọn các module hoặc thư mục bạn đảm nhiệm từ danh sách dự án. Khi commit mới sửa trực tiếp hoặc lan truyền ảnh hưởng vào vùng này, thông báo sẽ gắn nhãn “Chạm vùng bạn phụ trách”.
        </p>

        <div className="watch-selected-bar" aria-label="Danh sách vùng phụ trách đã chọn">
          {selectedPaths.length > 0 ? (
            <>
              {selectedPaths.map(path => (
                <span className="watch-selected-chip" key={path}>
                  <code>{path}</code>
                  <button
                    type="button"
                    className="watch-chip-remove"
                    aria-label={`Bỏ chọn ${path}`}
                    disabled={busy}
                    onClick={() => togglePath(path)}
                  >
                    ×
                  </button>
                </span>
              ))}
              <button
                type="button"
                className="watch-clear-btn"
                disabled={busy}
                onClick={() => setSelectedPaths([])}
              >
                Bỏ chọn tất cả
              </button>
            </>
          ) : (
            <span className="watch-empty-hint">
              Chưa chọn mục nào. Mở dropdown bên dưới để tích chọn thư mục / module bạn phụ trách.
            </span>
          )}
        </div>

        <div className="watch-dropdown" ref={dropdownRef}>
          <button
            type="button"
            className="watch-dropdown-trigger"
            aria-expanded={dropdownOpen}
            aria-haspopup="listbox"
            disabled={busy}
            onClick={() => setDropdownOpen(prev => !prev)}
          >
            <span>
              {optionsLoading
                ? 'Đang tải danh sách thư mục dự án…'
                : scopeOptions.length > 0
                  ? `Chọn thư mục / module từ dự án (${scopeOptions.length} mục)`
                  : 'Chưa có danh sách thư mục dự án (mở để nhập thủ công)'}
            </span>
            <span aria-hidden="true">{dropdownOpen ? '▴' : '▾'}</span>
          </button>

          {dropdownOpen && (
            <div className="watch-dropdown-panel" role="region" aria-label="Danh sách thư mục và module dự án">
              {scopeOptions.length > 0 ? (
                <>
                  <div className="watch-dropdown-search">
                    <input
                      type="search"
                      aria-label="Tìm thư mục hoặc module trong dự án"
                      value={scopeQuery}
                      onChange={e => setScopeQuery(e.target.value)}
                      placeholder="Tìm nhanh (vd: api, projects, auth, frontend)…"
                    />
                    <span className="muted" style={{ fontSize: 12, whiteSpace: 'nowrap' }}>
                      {groupedOptions.reduce((sum, [, items]) => sum + items.length, 0)} mục
                    </span>
                  </div>

                  <div className="watch-dropdown-list" role="listbox" aria-multiselectable="true">
                    {groupedOptions.length > 0 ? (
                      groupedOptions.map(([group, items]) => (
                        <div className="watch-option-group" key={group}>
                          <div className="watch-option-group-head">{group}/</div>
                          {items.map(opt => {
                            const checked = selectedPaths.includes(opt.path)
                            const limitReached = !checked && selectedPaths.length >= MAX_WATCH_PATHS
                            return (
                              <label
                                key={opt.path}
                                className={`watch-option-row${checked ? ' is-checked' : ''}${limitReached ? ' is-disabled' : ''}`}
                                style={{ paddingLeft: `${10 + Math.max(0, (opt.depth ?? 1) - 1) * 14}px` }}
                              >
                                <input
                                  type="checkbox"
                                  checked={checked}
                                  disabled={busy || limitReached}
                                  onChange={() => togglePath(opt.path)}
                                />
                                <code className="watch-option-path">{opt.path}</code>
                                <span className="watch-option-count">{opt.file_count ?? 0} file</span>
                              </label>
                            )
                          })}
                        </div>
                      ))
                    ) : (
                      <p className="watch-dropdown-empty">
                        Không thấy thư mục nào khớp “{scopeQuery}”.
                      </p>
                    )}
                  </div>

                  <div className="watch-dropdown-footer">
                    <span className="muted" style={{ fontSize: 12 }}>
                      {selectedPaths.length >= MAX_WATCH_PATHS
                        ? `Đã đạt giới hạn ${MAX_WATCH_PATHS} mục.`
                        : `Có thể tích nhiều mục (tối đa ${MAX_WATCH_PATHS}).`}
                    </span>
                    <button type="button" onClick={() => setDropdownOpen(false)}>
                      Xong
                    </button>
                  </div>
                </>
              ) : (
                <p className="watch-dropdown-empty">
                  Dự án chưa có dữ liệu cây thư mục đã đồng bộ. Bạn có thể mở tab Kiến trúc/Cấu trúc để đồng bộ hoặc dùng mục nhập đường dẫn tùy chọn bên dưới.
                </p>
              )}
            </div>
          )}
        </div>

        <details className="watch-custom-fallback">
          <summary>Thêm đường dẫn file/thư mục cụ thể thủ công (tùy chọn)</summary>
          <div className="watch-custom-row">
            <input
              type="text"
              aria-label="Nhập đường dẫn thư mục hoặc file thủ công"
              value={customPath}
              onChange={e => setCustomPath(e.target.value)}
              onKeyDown={e => {
                if (e.key === 'Enter') {
                  e.preventDefault()
                  addCustomPath()
                }
              }}
              placeholder="Ví dụ: backend/src/smartregression/api/routes/auth.py"
              disabled={busy}
            />
            <button type="button" disabled={busy || !customPath.trim()} onClick={addCustomPath}>
              Thêm mục
            </button>
          </div>
        </details>

        <div>
          <button type="submit" className="primary-button" disabled={busy}>
            {busy ? 'Đang lưu…' : 'Lưu vùng phụ trách'}
          </button>
        </div>
      </form>

      <section className="auth-card members-card">
        <h2>Thành viên dự án ({members.length})</h2>
        {loading && <p role="status">Đang tải danh sách thành viên…</p>}
        <ul className="members-list">
          {members.map(member => {
            const src = sourceLabel(member.github_source)
            const isSelf = member.user_id === me?.id
            const isEditing = editingMemberId === member.user_id
            return (
              <li className="member-row" key={member.user_id}>
                <div className="member-info">
                  {member.github_avatar_url ? (
                    <img className="commit-author-avatar" src={member.github_avatar_url} alt="" />
                  ) : (
                    <span className="commit-author-avatar" aria-hidden="true">
                      {member.display_name.slice(0, 1).toUpperCase()}
                    </span>
                  )}
                  <div className="member-info-text">
                    <strong>
                      {member.display_name} {isSelf && <span className="muted">(Bạn)</span>}
                    </strong>
                    <small>
                      <span className={`role-pill ${member.role === 'owner' ? 'is-owner' : 'is-member'}`}>
                        {member.role === 'owner' ? 'Chủ dự án' : 'Thành viên'}
                      </span>{' '}
                      {member.github_login ? (
                        <>
                          <strong>@{member.github_login}</strong>{' '}
                          <span className={`attribution-tag ${src.cls}`}>{src.text}</span>
                        </>
                      ) : (
                        <span className="attribution-tag">Chưa liên kết GitHub</span>
                      )}
                      {member.email && ` · ${member.email}`}
                    </small>
                    {(member.watch_paths?.length ?? 0) > 0 && (
                      <div className="member-watch-pills" aria-label="Vùng phụ trách của thành viên">
                        <span className="muted">Phụ trách:</span>
                        {member.watch_paths!.map(wp => (
                          <code key={wp} className="member-watch-pill">
                            {wp}
                          </code>
                        ))}
                      </div>
                    )}
                  </div>
                </div>

                <div className="member-actions">
                  {role === 'owner' && member.role === 'member' && !archived && (
                    isEditing ? (
                      <div className="member-github-inline">
                        <input
                          aria-label={`Username GitHub cho ${member.display_name}`}
                          value={editingGithub}
                          onChange={e => setEditingGithub(e.target.value)}
                          placeholder="https://github.com/... hoặc username"
                          disabled={busy}
                        />
                        <button type="button" className="primary-button" disabled={busy} onClick={() => void saveMemberGithub(member.user_id)}>
                          Lưu
                        </button>
                        <button type="button" disabled={busy} onClick={() => setEditingMemberId(null)}>
                          Hủy
                        </button>
                      </div>
                    ) : (
                      <>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => {
                            setEditingMemberId(member.user_id)
                            setEditingGithub(member.github_login ?? '')
                          }}
                        >
                          Gán / xác nhận GitHub
                        </button>
                        <button type="button" className="project-danger" disabled={busy} onClick={() => setRemoving(member)}>
                          Gỡ
                        </button>
                      </>
                    )
                  )}
                  {role === 'member' && isSelf && (
                    <button type="button" className="project-danger" disabled={busy} onClick={() => setRemoving(member)}>
                      Rời dự án
                    </button>
                  )}
                </div>
              </li>
            )
          })}
        </ul>
      </section>

      {role === 'owner' && !archived && (
        <section className="auth-card members-card">
          <h2>Mời thành viên mới (chỉ Chủ dự án)</h2>
          <p className="muted" style={{ margin: 0, fontSize: 13 }}>
            Để trống email để tạo liên kết mời dùng một lần (hiệu lực 7 ngày), hoặc nhập email để lời mời xuất hiện ngay trong chuông Thông báo của người đó.
          </p>
          <form className="invite-form-row" onSubmit={event => void createInvite(event)} aria-busy={busy}>
            <div className="field">
              <label htmlFor="invite-email">Email thành viên (không bắt buộc)</label>
              <input
                id="invite-email"
                type="email"
                value={inviteEmail}
                onChange={e => setInviteEmail(e.target.value)}
                placeholder="thanhvien@example.com (để trống nếu muốn lấy link)"
                disabled={busy}
              />
            </div>
            <button type="submit" className="primary-button" disabled={busy}>
              {busy ? 'Đang tạo…' : 'Tạo lời mời'}
            </button>
          </form>

          {createdInvite && (
            <div className="invite-link-result">
              <strong>Liên kết mời 7 ngày (chỉ hiển thị một lần):</strong>
              <div className="invite-link-code">
                <input readOnly value={shareableUrl} aria-label="Liên kết mời dự án" onFocus={e => e.currentTarget.select()} />
                <button type="button" onClick={() => void copyLink()}>
                  {copied ? 'Đã sao chép ✓' : 'Sao chép liên kết'}
                </button>
              </div>
            </div>
          )}

          {invites.length > 0 && (
            <>
              <h3 style={{ margin: '4px 0 0', fontSize: 14 }}>Lời mời đã tạo</h3>
              <ul className="members-list">
                {invites.map(inv => (
                  <li className="member-row" key={inv.id}>
                    <div className="member-info-text">
                      <strong>{inv.invited_email || 'Liên kết mời công khai (dùng 1 lần)'}</strong>
                      <small>
                        Trạng thái: {inv.status === 'pending' ? 'Đang chờ' : inv.status === 'accepted' ? 'Đã tham gia' : inv.status === 'revoked' ? 'Đã thu hồi' : 'Hết hạn'} · Hết hạn{' '}
                        {new Date(inv.expires_at).toLocaleString('vi-VN')}
                      </small>
                    </div>
                    {inv.status === 'pending' && (
                      <button type="button" className="project-danger" disabled={busy} onClick={() => void revokeInvite(inv.id)}>
                        Thu hồi
                      </button>
                    )}
                  </li>
                ))}
              </ul>
            </>
          )}
        </section>
      )}

      <ConfirmDialog
        open={removing !== null}
        title={removing?.user_id === me?.id ? 'Rời khỏi dự án này?' : `Gỡ ${removing?.display_name ?? ''} khỏi dự án?`}
        confirmLabel={removing?.user_id === me?.id ? 'Rời dự án' : 'Gỡ thành viên'}
        onClose={() => setRemoving(null)}
        onConfirm={() => {
          const target = removing
          setRemoving(null)
          if (target) void confirmRemove(target)
        }}
      >
        {removing?.user_id === me?.id
          ? 'Bạn sẽ không còn nhìn thấy dự án này hoặc nhận thông báo commit mới từ dự án cho đến khi được mời lại.'
          : `${removing?.display_name} sẽ mất quyền truy cập dự án và dừng nhận thông báo commit mới.`}
      </ConfirmDialog>
    </section>
  )
}
