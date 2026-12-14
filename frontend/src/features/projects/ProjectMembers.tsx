import { useEffect, useMemo, useRef, useState } from 'react'
import type { components } from '../../types/generated'
import { AccountError, productRequest } from '../auth/authClient'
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
type WatchServiceOption = components['schemas']['WatchServiceOption']

const MAX_WATCH_PATHS = 20

function serviceCategoryLabel(category: string): string {
  switch (category.toLowerCase()) {
    case 'frontend':
    case 'mobile':
      return 'Client App'
    case 'infrastructure':
      return 'Gateway / Edge'
    case 'backend':
    case 'worker':
      return 'Service'
    case 'database':
      return 'Database'
    case 'messaging':
      return 'Hàng đợi & sự kiện'
    case 'external':
      return 'External Service'
    default:
      return 'Thành phần'
  }
}

function sourceLabel(source: Member['github_source']): { text: string; cls: string } {
  if (source === 'owner_mapped') return { text: '✓ Đã xác nhận', cls: 'is-emerald' }
  if (source === 'profile_link') return { text: 'Theo hồ sơ', cls: 'is-subtle' }
  return { text: 'Chưa liên kết', cls: 'is-muted' }
}

function inviteStatusMeta(status: Invite['status']): { text: string; cls: string } {
  if (status === 'pending') return { text: 'Đang chờ', cls: 'is-warn' }
  if (status === 'accepted') return { text: '✓ Đã tham gia', cls: 'is-emerald' }
  if (status === 'revoked') return { text: 'Đã thu hồi', cls: 'is-muted' }
  return { text: 'Hết hạn', cls: 'is-muted' }
}

export function ProjectMembers({
  projectId,
  projectTitle,
  repositorySlug,
  role,
  archived,
  onLeft,
}: {
  projectId: string
  projectTitle?: string
  repositorySlug?: string
  role: 'owner' | 'member'
  archived: boolean
  onLeft?: () => void
}) {
  const { state } = useAuth()
  const me = state.kind === 'user' ? state.user : null
  const [members, setMembers] = useState<Member[]>([])
  const [invites, setInvites] = useState<Invite[]>([])
  const [targetMemberId, setTargetMemberId] = useState<string>('')
  const [selectedPaths, setSelectedPaths] = useState<string[]>([])
  const [scopeOptions, setScopeOptions] = useState<WatchScopeOption[]>([])
  const [serviceOptions, setServiceOptions] = useState<WatchServiceOption[]>([])
  const [architectureReady, setArchitectureReady] = useState(false)
  const [optionsLoading, setOptionsLoading] = useState(true)
  const [serviceDropdownOpen, setServiceDropdownOpen] = useState(false)
  const [serviceQuery, setServiceQuery] = useState('')
  const [dropdownOpen, setDropdownOpen] = useState(false)
  const [scopeQuery, setScopeQuery] = useState('')
  const [inviteEmail, setInviteEmail] = useState('')
  const [createdInvite, setCreatedInvite] = useState<InviteCreated | null>(null)
  const [copied, setCopied] = useState(false)
  const [editingMemberId, setEditingMemberId] = useState<string | null>(null)
  const [editingGithub, setEditingGithub] = useState('')
  const [removing, setRemoving] = useState<Member | null>(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [inviteError, setInviteError] = useState('')
  const [notice, setNotice] = useState('')
  const [refreshTick, setRefreshTick] = useState(0)
  const serviceDropdownRef = useRef<HTMLDivElement>(null)
  const dropdownRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    let cancelled = false
    let inFlight = false

    const fetchLatest = (syncSelected: boolean, silent: boolean) => {
      if (inFlight) return
      inFlight = true
      Promise.all([
        productRequest<MemberList>(`/projects/${projectId}/members`),
        role === 'owner' ? productRequest<Invite[]>(`/projects/${projectId}/invites`) : Promise.resolve<Invite[]>([]),
      ])
        .then(([list, inv]) => {
          if (cancelled) return
          setMembers(list.items)
          if (syncSelected) {
            setTargetMemberId(prev => {
              const validPrev = role === 'owner' && prev && list.items.some(m => m.user_id === prev) ? prev : ''
              const nextId = validPrev || me?.id || list.items[0]?.user_id || ''
              const target = list.items.find(m => m.user_id === nextId)
              if (target) setSelectedPaths(target.watch_paths ?? [])
              return nextId
            })
          }
          if (role === 'owner') setInvites(inv)
          if (!silent) setError('')
        })
        .catch(cause => {
          if (!cancelled && !silent) {
            setError(cause instanceof Error ? cause.message : 'Chưa tải được danh sách thành viên.')
          }
        })
        .finally(() => {
          inFlight = false
          if (!cancelled && !silent) setLoading(false)
        })
    }

    fetchLatest(true, false)

    const syncFromBackground = () => {
      if (document.visibilityState !== 'visible') return
      fetchLatest(role !== 'owner', true)
    }

    const timer = window.setInterval(syncFromBackground, 5000)
    window.addEventListener('focus', syncFromBackground)
    document.addEventListener('visibilitychange', syncFromBackground)

    return () => {
      cancelled = true
      window.clearInterval(timer)
      window.removeEventListener('focus', syncFromBackground)
      document.removeEventListener('visibilitychange', syncFromBackground)
    }
  }, [projectId, role, me?.id, refreshTick])

  useEffect(() => {
    let cancelled = false
    productRequest<WatchScopeOptions>(`/projects/${projectId}/members/watch-options`)
      .then(data => {
        if (!cancelled) {
          setScopeOptions(data.options ?? [])
          setServiceOptions(data.services ?? [])
          setArchitectureReady(Boolean(data.architecture_ready))
        }
      })
      .catch(() => {
        if (!cancelled) {
          setScopeOptions([])
          setServiceOptions([])
          setArchitectureReady(false)
        }
      })
      .finally(() => {
        if (!cancelled) setOptionsLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [projectId, role])

  useEffect(() => {
    if (!dropdownOpen && !serviceDropdownOpen) return
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setDropdownOpen(false)
        setServiceDropdownOpen(false)
      }
    }
    const onClickOutside = (event: MouseEvent) => {
      const target = event.target as Node
      if (dropdownOpen && dropdownRef.current && !dropdownRef.current.contains(target)) {
        setDropdownOpen(false)
      }
      if (
        serviceDropdownOpen &&
        serviceDropdownRef.current &&
        !serviceDropdownRef.current.contains(target)
      ) {
        setServiceDropdownOpen(false)
      }
    }
    window.addEventListener('keydown', onKey)
    document.addEventListener('click', onClickOutside)
    return () => {
      window.removeEventListener('keydown', onKey)
      document.removeEventListener('click', onClickOutside)
    }
  }, [dropdownOpen, serviceDropdownOpen])

  const serviceByWatchPath = useMemo(() => {
    const map = new Map<string, WatchServiceOption>()
    for (const svc of serviceOptions) {
      map.set(svc.watch_path, svc)
    }
    return map
  }, [serviceOptions])

  const groupedServices = useMemo(() => {
    const query = serviceQuery.trim().toLowerCase()
    const filtered = query
      ? serviceOptions.filter(
          item =>
            item.label.toLowerCase().includes(query) ||
            item.watch_path.toLowerCase().includes(query) ||
            (item.technology ?? '').toLowerCase().includes(query) ||
            serviceCategoryLabel(item.category).toLowerCase().includes(query),
        )
      : serviceOptions
    const map = new Map<string, WatchServiceOption[]>()
    for (const item of filtered) {
      const group = serviceCategoryLabel(item.category)
      const list = map.get(group) ?? []
      list.push(item)
      map.set(group, list)
    }
    return [...map.entries()]
  }, [serviceOptions, serviceQuery])

  function formatWatchChip(wp: string): { label: string; badge: string | null } {
    const svc = serviceByWatchPath.get(wp)
    if (svc) {
      return { label: svc.label, badge: serviceCategoryLabel(svc.category) }
    }
    if (wp.startsWith('@service/')) {
      return { label: wp.slice('@service/'.length), badge: 'Thành phần' }
    }
    return { label: wp, badge: null }
  }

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

  const configuredMembersCount = useMemo(
    () => members.filter(m => (m.watch_paths?.length ?? 0) > 0).length,
    [members],
  )

  const visibleInvites = useMemo(
    () => invites.filter(inv => inv.status !== 'revoked'),
    [invites],
  )

  const effectiveTargetId = useMemo(() => {
    if (role !== 'owner') return me?.id ?? ''
    if (targetMemberId && members.some(m => m.user_id === targetMemberId)) return targetMemberId
    return me?.id ?? members[0]?.user_id ?? ''
  }, [role, targetMemberId, members, me?.id])

  const targetMember = useMemo(
    () => members.find(m => m.user_id === effectiveTargetId) ?? null,
    [members, effectiveTargetId],
  )

  function selectTargetMember(memberId: string) {
    setTargetMemberId(memberId)
    const found = members.find(m => m.user_id === memberId)
    setSelectedPaths(found?.watch_paths ?? [])
    setError('')
    setNotice('')
  }

  function togglePath(path: string) {
    setSelectedPaths(prev => {
      if (prev.includes(path)) return prev.filter(item => item !== path)
      if (prev.length >= MAX_WATCH_PATHS) return prev
      return [...prev, path]
    })
  }

  async function saveWatchPaths(event: React.FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const isAssigningOther = role === 'owner' && Boolean(effectiveTargetId) && effectiveTargetId !== me?.id
      const endpoint = isAssigningOther
        ? `/projects/${projectId}/members/${effectiveTargetId}/watch-paths`
        : `/projects/${projectId}/members/me/watch-paths`
      const saved = await productRequest<WatchPaths>(endpoint, 'PUT', { paths: selectedPaths })
      setSelectedPaths(saved.paths ?? [])
      setDropdownOpen(false)
      setServiceDropdownOpen(false)
      setNotice(
        isAssigningOther && targetMember
          ? `Đã lưu vùng phụ trách cho ${targetMember.display_name}. Commit chạm vùng này sẽ báo đích danh thành viên đó.`
          : 'Đã lưu vùng phụ trách của bạn. Các commit chạm vùng này sẽ được làm nổi bật.',
      )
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
    const email = inviteEmail.trim()
    if (!email) {
      setInviteError('Vui lòng nhập email của tài khoản đã đăng ký trên hệ thống.')
      return
    }
    if (!/^[^\s@]+@[^\s@]+\.[A-Za-z]{2,}$/.test(email) || email.toLowerCase().endsWith('.invalid')) {
      setInviteError('Địa chỉ email không hợp lệ. Vui lòng nhập đúng định dạng email.')
      return
    }
    setBusy(true)
    setError('')
    setInviteError('')
    setNotice('')
    setCopied(false)
    setCreatedInvite(null)
    try {
      const created = await productRequest<InviteCreated>(`/projects/${projectId}/invites`, 'POST', {
        invited_email: email,
      })
      setCreatedInvite(created)
      setInviteEmail('')
      setNotice(
        `Đã gửi lời mời tới ${created.invite.invited_email}. Thành viên sẽ thấy lời mời ngay trong chuông Thông báo.`,
      )
      setRefreshTick(v => v + 1)
    } catch (cause) {
      const msg =
        cause instanceof AccountError && cause.status === 422 && cause.code === 'invalid_request'
          ? 'Địa chỉ email không hợp lệ. Vui lòng nhập đúng định dạng email.'
          : cause instanceof Error
            ? cause.message
            : 'Chưa tạo được lời mời.'
      setInviteError(msg)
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
    <section className="pm-shell" aria-label="Thành viên và vùng phụ trách">
      <div className="pm-topbar">
        <div className="pm-topbar-left">
          <h2 className="pm-topbar-title">
            Thành viên &amp; Phạm vi phụ trách{projectTitle ? ` — ${projectTitle}` : ''}
          </h2>
          {repositorySlug && <code className="pm-repo-slug">{repositorySlug}</code>}
          <span className="pm-topbar-meta">
            {members.length} thành viên · {configuredMembersCount} đã gán vùng theo dõi
          </span>
        </div>
        <span className="pm-pill is-emerald">Thông báo đúng người · Xác nhận 2 chiều</span>
      </div>

      {error && <FormNotice error>{error}</FormNotice>}
      {notice && <FormNotice>{notice}</FormNotice>}

      <div className="pm-workspace">
        {/* LEFT COLUMN: Team members & scope routing (Home Panel 04 style) */}
        <div className="pm-col-main">
          <section className="pm-window" aria-label="Danh sách thành viên dự án">
            <div className="pm-win-bar">
              <div className="pm-win-bar-left">
                <strong>Thông báo ảnh hưởng chéo theo phạm vi phụ trách</strong>
                <span className="pm-count-tag">{members.length}</span>
              </div>
              <span className="pm-pill is-emerald">Đúng người</span>
            </div>

            <div className="pm-win-body">
              {loading && <p className="pm-loading" role="status">Đang tải danh sách thành viên…</p>}

              <ul className="pm-member-list">
                {members.map(member => {
                  const src = sourceLabel(member.github_source)
                  const isSelf = member.user_id === me?.id
                  const isEditing = editingMemberId === member.user_id
                  const watchPaths = member.watch_paths ?? []
                  const hasScope = watchPaths.length > 0
                  const isSelectedTarget = role === 'owner' && !archived && member.user_id === effectiveTargetId

                  return (
                    <li
                      className={`pm-member-card${hasScope ? ' is-watched' : ''}${isSelf ? ' is-self' : ''}${isSelectedTarget ? ' is-selected-target' : ''}`}
                      key={member.user_id}
                    >
                      <div className="pm-member-head">
                        <div className="pm-member-identity">
                          {member.github_avatar_url ? (
                            <img className="pm-avatar" src={member.github_avatar_url} alt="" />
                          ) : (
                            <span className="pm-avatar" aria-hidden="true">
                              {member.display_name.slice(0, 1).toUpperCase()}
                            </span>
                          )}
                          <div className="pm-member-name-wrap">
                            <div className="pm-member-title-line">
                              <strong>{member.display_name}</strong>
                              {isSelf && <span className="pm-self-tag">Bạn</span>}
                              {member.github_login ? (
                                <code className="pm-handle">@{member.github_login}</code>
                              ) : (
                                <span className="pm-muted-inline">Chưa liên kết GitHub</span>
                              )}
                            </div>
                            {member.email && <span className="pm-email">{member.email}</span>}
                          </div>
                        </div>

                        <div className="pm-member-badges">
                          <span className={`pm-pill ${member.role === 'owner' ? 'is-emerald' : 'is-subtle'}`}>
                            {member.role === 'owner' ? 'Chủ dự án' : 'Thành viên'}
                          </span>
                          {member.github_login && (
                            <span className={`pm-pill ${src.cls}`}>{src.text}</span>
                          )}
                        </div>
                      </div>

                      <div className="pm-member-scope-row">
                        {hasScope ? (
                          <div className="pm-scope-tags" aria-label="Vùng phụ trách của thành viên">
                            <span className="pm-scope-label">Phụ trách</span>
                            {watchPaths.map(wp => {
                              const chip = formatWatchChip(wp)
                              return (
                                <code key={wp} className={`pm-path-chip${chip.badge ? ' is-service' : ''}`}>
                                  {chip.badge ? `${chip.badge}: ${chip.label}` : chip.label}
                                </code>
                              )
                            })}
                          </div>
                        ) : (
                          <span className="pm-scope-empty">
                            Chưa gán thư mục phụ trách · Không làm phiền khi commit ngoài vùng
                          </span>
                        )}

                        <span className={`pm-pill ${hasScope ? 'is-emerald' : 'is-muted'}`}>
                          {hasScope ? `✓ Theo dõi ${watchPaths.length} vùng` : '0 vùng theo dõi'}
                        </span>
                      </div>

                      {((role === 'owner' && !archived) || (role === 'member' && isSelf)) && (
                        <div className="pm-member-footer">
                          {role === 'owner' && !archived && !isEditing && (
                            <button
                              type="button"
                              className={`pm-btn${isSelectedTarget ? ' is-selected-btn' : ''}`}
                              disabled={busy}
                              onClick={() => selectTargetMember(member.user_id)}
                            >
                              {isSelectedTarget ? '✓ Đang phân vùng' : 'Phân vùng'}
                            </button>
                          )}
                          {role === 'owner' && member.role === 'member' && !archived && (
                            isEditing ? (
                              <div className="pm-github-inline">
                                <input
                                  type="text"
                                  aria-label={`Username GitHub cho ${member.display_name}`}
                                  value={editingGithub}
                                  onChange={e => setEditingGithub(e.target.value)}
                                  placeholder="https://github.com/... hoặc username"
                                  disabled={busy}
                                />
                                <button
                                  type="button"
                                  className="pm-btn is-primary"
                                  disabled={busy}
                                  onClick={() => void saveMemberGithub(member.user_id)}
                                >
                                  Lưu
                                </button>
                                <button
                                  type="button"
                                  className="pm-btn"
                                  disabled={busy}
                                  onClick={() => setEditingMemberId(null)}
                                >
                                  Hủy
                                </button>
                              </div>
                            ) : (
                              <>
                                <button
                                  type="button"
                                  className="pm-btn"
                                  disabled={busy}
                                  onClick={() => {
                                    setEditingMemberId(member.user_id)
                                    setEditingGithub(member.github_login ?? '')
                                  }}
                                >
                                  Gán / xác nhận GitHub
                                </button>
                                <button
                                  type="button"
                                  className="pm-btn is-danger"
                                  disabled={busy}
                                  onClick={() => setRemoving(member)}
                                >
                                  Gỡ thành viên
                                </button>
                              </>
                            )
                          )}
                          {role === 'member' && isSelf && (
                            <button
                              type="button"
                              className="pm-btn is-danger"
                              disabled={busy}
                              onClick={() => setRemoving(member)}
                            >
                              Rời dự án
                            </button>
                          )}
                        </div>
                      )}
                    </li>
                  )
                })}
              </ul>
            </div>
          </section>
        </div>

        {/* RIGHT COLUMN: Owner Scope Assignment + Invite Box (Member sees read-only assigned scope) */}
        <div className="pm-col-side">
          {role === 'owner' ? (
            <form className="pm-window" onSubmit={event => void saveWatchPaths(event)} aria-busy={busy}>
              <div className="pm-win-bar">
                <strong>Phân công vùng phụ trách</strong>
                <span className={`pm-pill ${selectedPaths.length > 0 ? 'is-emerald' : 'is-muted'}`}>
                  {selectedPaths.length}/{MAX_WATCH_PATHS} mục
                </span>
              </div>

              <div className="pm-win-body">
                {members.length > 0 && (
                  <div className="pm-target-picker">
                    <label htmlFor="pm-target-member">Gán thành phần / thư mục cho thành viên</label>
                    <select
                      id="pm-target-member"
                      value={effectiveTargetId}
                      disabled={busy || archived}
                      onChange={e => selectTargetMember(e.target.value)}
                    >
                      {members.map(m => (
                        <option key={m.user_id} value={m.user_id}>
                          {m.display_name}{m.user_id === me?.id ? ' (Bạn)' : ''} — {m.role === 'owner' ? 'Chủ dự án' : 'Thành viên'} ({m.watch_paths?.length ?? 0} vùng)
                        </option>
                      ))}
                    </select>
                  </div>
                )}

                <p className="pm-desc">
                  {targetMember && targetMember.user_id !== me?.id
                    ? `Các commit sửa trực tiếp hoặc lan truyền vào vùng đã chọn sẽ báo đích danh cho ${targetMember.display_name}.`
                    : 'Commit sửa trực tiếp hoặc lan truyền vào các vùng này sẽ gắn nhãn “Chạm vùng bạn phụ trách” trong chuông thông báo.'}
                </p>

                <div className="pm-selected-bar" aria-label="Danh sách vùng phụ trách đã chọn">
                  {selectedPaths.length > 0 ? (
                    <>
                      {selectedPaths.map(path => {
                        const chip = formatWatchChip(path)
                        return (
                          <span className="pm-selected-chip" key={path}>
                            <code>{chip.badge ? `${chip.badge}: ${chip.label}` : chip.label}</code>
                            <button
                              type="button"
                              className="pm-chip-remove"
                              aria-label={`Bỏ chọn ${chip.label}`}
                              disabled={busy || archived}
                              onClick={() => togglePath(path)}
                            >
                              ×
                            </button>
                          </span>
                        )
                      })}
                      <button
                        type="button"
                        className="pm-clear-btn"
                        disabled={busy || archived}
                        onClick={() => setSelectedPaths([])}
                      >
                        Xóa hết
                      </button>
                    </>
                  ) : (
                    <span className="pm-empty-hint">
                      Chưa chọn mục nào. Chọn thành phần / service kiến trúc hoặc thư mục bên dưới để phân công.
                    </span>
                  )}
                </div>

                <div className="watch-dropdown" ref={serviceDropdownRef}>
                  <button
                    type="button"
                    className="pm-dropdown-trigger"
                    aria-expanded={serviceDropdownOpen}
                    aria-haspopup="listbox"
                    disabled={busy || archived}
                    onClick={() => {
                      setDropdownOpen(false)
                      setServiceDropdownOpen(prev => !prev)
                    }}
                  >
                    <span>
                      {optionsLoading
                        ? 'Đang tải danh sách thành phần kiến trúc…'
                        : serviceOptions.length > 0
                          ? `Chọn thành phần / service phụ trách (${serviceOptions.length} thành phần)`
                          : architectureReady
                            ? 'Chưa có thành phần kiến trúc để phân công'
                            : 'Chưa phân tích sơ đồ kiến trúc (mở tab Kiến trúc trước)'}
                    </span>
                    <span aria-hidden="true">{serviceDropdownOpen ? '▴' : '▾'}</span>
                  </button>

                  {serviceDropdownOpen && (
                    <div className="watch-dropdown-panel" role="region" aria-label="Danh sách thành phần từ sơ đồ kiến trúc">
                      {serviceOptions.length > 0 ? (
                        <>
                          <div className="watch-dropdown-search">
                            <input
                              type="text"
                              aria-label="Tìm thành phần hoặc service trong sơ đồ kiến trúc"
                              value={serviceQuery}
                              onChange={e => setServiceQuery(e.target.value)}
                              placeholder="Tìm nhanh thành phần (vd: api-gateway, course-service, RabbitMQ)…"
                            />
                            <span className="muted" style={{ fontSize: 12, whiteSpace: 'nowrap' }}>
                              {groupedServices.reduce((sum, [, items]) => sum + items.length, 0)} thành phần
                            </span>
                          </div>

                          <div className="watch-dropdown-list" role="listbox" aria-multiselectable="true">
                            {groupedServices.length > 0 ? (
                              groupedServices.map(([group, items]) => (
                                <div className="watch-option-group" key={group}>
                                  <div className="watch-option-group-head">{group}</div>
                                  {items.map(svc => {
                                    const checked = selectedPaths.includes(svc.watch_path)
                                    const limitReached = !checked && selectedPaths.length >= MAX_WATCH_PATHS
                                    return (
                                      <label
                                        key={svc.id}
                                        className={`watch-option-row${checked ? ' is-checked' : ''}${limitReached ? ' is-disabled' : ''}`}
                                      >
                                        <input
                                          type="checkbox"
                                          checked={checked}
                                          disabled={busy || limitReached}
                                          onChange={() => togglePath(svc.watch_path)}
                                        />
                                        <span className="watch-service-label">
                                          <strong>{svc.label}</strong>
                                          {svc.path_kind === 'directory' && (
                                            <code className="watch-service-path">{svc.watch_path}/</code>
                                          )}
                                        </span>
                                        {svc.technology && (
                                          <span className="watch-option-count">{svc.technology}</span>
                                        )}
                                      </label>
                                    )
                                  })}
                                </div>
                              ))
                            ) : (
                              <p className="watch-dropdown-empty">
                                Không thấy thành phần nào khớp “{serviceQuery}”.
                              </p>
                            )}
                          </div>

                          <div className="watch-dropdown-footer">
                            <span className="muted" style={{ fontSize: 12 }}>
                              {selectedPaths.length >= MAX_WATCH_PATHS
                                ? `Đã đạt giới hạn ${MAX_WATCH_PATHS} mục.`
                                : `Đồng bộ trực tiếp theo ${serviceOptions.length} thành phần trên sơ đồ kiến trúc.`}
                            </span>
                            <button type="button" className="pm-btn" onClick={() => setServiceDropdownOpen(false)}>
                              Xong
                            </button>
                          </div>
                        </>
                      ) : (
                        <p className="watch-dropdown-empty">
                          Dự án chưa có sơ đồ kiến trúc đã phân tích. Hãy mở tab Kiến trúc và bấm «Đọc và cập nhật kiến trúc» để hiển thị danh sách thành phần tại đây.
                        </p>
                      )}
                    </div>
                  )}
                </div>

                <div className="watch-dropdown" ref={dropdownRef}>
                  <button
                    type="button"
                    className="pm-dropdown-trigger"
                    aria-expanded={dropdownOpen}
                    aria-haspopup="listbox"
                    disabled={busy || archived}
                    onClick={() => {
                      setServiceDropdownOpen(false)
                      setDropdownOpen(prev => !prev)
                    }}
                  >
                    <span>
                      {optionsLoading
                        ? 'Đang tải danh sách thư mục dự án…'
                        : scopeOptions.length > 0
                          ? `Chọn thư mục / module từ dự án (${scopeOptions.length} mục)`
                          : 'Chưa có danh sách thư mục dự án'}
                    </span>
                    <span aria-hidden="true">{dropdownOpen ? '▴' : '▾'}</span>
                  </button>

                  {dropdownOpen && (
                    <div className="watch-dropdown-panel" role="region" aria-label="Danh sách thư mục và module dự án">
                      {scopeOptions.length > 0 ? (
                        <>
                          <div className="watch-dropdown-search">
                            <input
                              type="text"
                              aria-label="Tìm thư mục hoặc module trong dự án"
                              value={scopeQuery}
                              onChange={e => setScopeQuery(e.target.value)}
                              placeholder="Tìm nhanh (vd: api, auth, gateway, frontend)…"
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
                            <button type="button" className="pm-btn" onClick={() => setDropdownOpen(false)}>
                              Xong
                            </button>
                          </div>
                        </>
                      ) : (
                        <p className="watch-dropdown-empty">
                          Dự án chưa có dữ liệu cây thư mục đã đồng bộ. Hãy mở tab Kiến trúc hoặc Cấu trúc để đồng bộ dự án.
                        </p>
                      )}
                    </div>
                  )}
                </div>
              </div>

              <div className="pm-win-footer">
                <span className="pm-footer-hint">
                  {targetMember && targetMember.user_id !== me?.id
                    ? `Đang chỉnh cho: ${targetMember.display_name}`
                    : 'Chỉ gửi thông báo khi chạm vùng chọn'}
                </span>
                <button type="submit" className="pm-btn is-primary" disabled={busy || archived}>
                  {busy
                    ? 'Đang lưu…'
                    : targetMember && targetMember.user_id !== me?.id
                      ? `Lưu cho ${targetMember.display_name}`
                      : 'Lưu vùng phụ trách'}
                </button>
              </div>
            </form>
          ) : (
            <section className="pm-window" aria-label="Vùng thư mục bạn được phân công">
              <div className="pm-win-bar">
                <strong>Vùng thư mục bạn được phân công</strong>
                <span className="pm-pill is-muted">Chỉ xem · Do Chủ dự án gán</span>
              </div>

              <div className="pm-win-body">
                <p className="pm-desc">
                  Phạm vi module phụ trách do Chủ dự án phân công. Khi có commit sửa trực tiếp hoặc lan truyền vào các vùng dưới đây, bạn sẽ nhận thông báo đích danh và có thể xác nhận 2 chiều.
                </p>

                <div className="pm-selected-bar" aria-label="Danh sách vùng được phân công">
                  {selectedPaths.length > 0 ? (
                    selectedPaths.map(path => {
                      const chip = formatWatchChip(path)
                      return (
                        <code className={`pm-path-chip${chip.badge ? ' is-service' : ''}`} key={path}>
                          {chip.badge ? `${chip.badge}: ${chip.label}` : chip.label}
                        </code>
                      )
                    })
                  ) : (
                    <span className="pm-empty-hint">
                      Chủ dự án chưa phân công thành phần hoặc thư mục phụ trách cho bạn.
                    </span>
                  )}
                </div>
              </div>
            </section>
          )}

          {role === 'owner' && !archived && (
            <section className="pm-window" aria-label="Mời thành viên mới">
              <div className="pm-win-bar">
                <strong>Mời thành viên mới</strong>
                <span className="pm-pill is-muted">Hiệu lực 7 ngày</span>
              </div>

              <div className="pm-win-body">
                <p className="pm-desc">
                  Chỉ mời được các tài khoản đã đăng ký trên SmartRegression AI. Nhập email để gửi lời mời trực tiếp vào chuông Thông báo của thành viên.
                </p>

                <form className="pm-invite-form" onSubmit={event => void createInvite(event)} aria-busy={busy}>
                  <input
                    id="invite-email"
                    type="email"
                    required
                    aria-label="Email tài khoản thành viên đã đăng ký"
                    value={inviteEmail}
                    onChange={e => {
                      setInviteEmail(e.target.value)
                      if (inviteError) setInviteError('')
                    }}
                    placeholder="thanhvien@gmail.com (tài khoản đã đăng ký)"
                    disabled={busy}
                  />
                  <button type="submit" className="pm-btn is-primary" disabled={busy || !inviteEmail.trim()}>
                    {busy ? 'Đang gửi…' : 'Gửi lời mời'}
                  </button>
                </form>

                {inviteError && <FormNotice error>{inviteError}</FormNotice>}

                {createdInvite && (
                  <div className="pm-invite-result">
                    <div className="pm-invite-result-head">
                      <strong>Liên kết mời 7 ngày</strong>
                      <span>Chỉ hiển thị một lần</span>
                    </div>
                    <div className="pm-invite-link-row">
                      <input
                        readOnly
                        value={shareableUrl}
                        aria-label="Liên kết mời dự án"
                        onFocus={e => e.currentTarget.select()}
                      />
                      <button type="button" className="pm-btn is-primary" onClick={() => void copyLink()}>
                        {copied ? 'Đã sao chép ✓' : 'Sao chép'}
                      </button>
                    </div>
                  </div>
                )}

                {visibleInvites.length > 0 && (
                  <div className="pm-invites-section">
                    <div className="pm-invites-title">Lời mời đã tạo ({visibleInvites.length})</div>
                    <ul className="pm-invites-list">
                      {visibleInvites.map(inv => {
                        const meta = inviteStatusMeta(inv.status)
                        return (
                          <li className="pm-invite-row" key={inv.id}>
                            <div className="pm-invite-info">
                              <strong>{inv.invited_email || 'Liên kết mời công khai (1 lần)'}</strong>
                              <small>Hết hạn {new Date(inv.expires_at).toLocaleString('vi-VN')}</small>
                            </div>
                            <div className="pm-invite-actions">
                              <span className={`pm-pill ${meta.cls}`}>{meta.text}</span>
                              {inv.status === 'pending' && (
                                <button
                                  type="button"
                                  className="pm-btn is-danger"
                                  disabled={busy}
                                  onClick={() => void revokeInvite(inv.id)}
                                >
                                  Thu hồi
                                </button>
                              )}
                            </div>
                          </li>
                        )
                      })}
                    </ul>
                  </div>
                )}
              </div>
            </section>
          )}
        </div>
      </div>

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
