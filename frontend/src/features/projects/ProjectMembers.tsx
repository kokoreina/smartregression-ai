import { useEffect, useState } from 'react'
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
  const [watchText, setWatchText] = useState('')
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
        if (mine) setWatchText((mine.watch_paths ?? []).join('\n'))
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

  async function saveWatchPaths(event: React.FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const paths = watchText
        .split('\n')
        .map(line => line.trim())
        .filter(Boolean)
      const saved = await productRequest<WatchPaths>(
        `/projects/${projectId}/members/me/watch-paths`,
        'PUT',
        { paths },
      )
      setWatchText((saved.paths ?? []).join('\n'))
      setNotice('Đã lưu vùng thư mục bạn phụ trách. Các commit chạm vùng này sẽ được làm nổi bật.')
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
        <h2>Vùng thư mục tôi phụ trách</h2>
        <p className="muted" style={{ margin: 0, fontSize: 13 }}>
          Mỗi dòng một thư mục hoặc file tương đối (ví dụ: <code>frontend/src</code>, <code>backend/src/smartregression/api</code>). Khi commit mới sửa trực tiếp hoặc lan truyền ảnh hưởng vào vùng này, thông báo sẽ gắn nhãn “Chạm vùng bạn phụ trách”.
        </p>
        <textarea
          className="watch-paths-textarea"
          aria-label="Danh sách đường dẫn thư mục tôi phụ trách"
          value={watchText}
          onChange={e => setWatchText(e.target.value)}
          placeholder={'frontend/src\nbackend/src'}
          disabled={busy}
        />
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
