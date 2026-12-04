import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import type { components } from '../../types/generated'
import { productRequest } from '../auth/authClient'
import { FormNotice } from '../auth/AuthViews'
import { notifyRefresh } from './notificationEvents'
import './notifications.css'

type NotificationPage = components['schemas']['CommitNotificationPage']
type NotificationItem = components['schemas']['CommitNotificationItem']
type AiPreview = components['schemas']['CommitDigestAiPreview']
type AiSummary = components['schemas']['CommitDigestAiSummary']

function attributionBadge(source: string): { label: string; cls: string } {
  if (source === 'owner_mapped') return { label: 'Chủ dự án xác nhận', cls: 'is-mapped' }
  if (source === 'profile_link') return { label: 'Theo hồ sơ', cls: 'is-profile' }
  return { label: 'Chưa liên kết tài khoản', cls: '' }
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
  const [cursor, setCursor] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [syncing, setSyncing] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [refreshTick, setRefreshTick] = useState(0)

  // Shared AI digest opt-in preview modal state (Owner only)
  const [previewTarget, setPreviewTarget] = useState<NotificationItem | null>(null)
  const [preview, setPreview] = useState<AiPreview | null>(null)
  const [previewLoading, setPreviewLoading] = useState(false)
  const [agreed, setAgreed] = useState(false)
  const [aiGenerating, setAiGenerating] = useState(false)
  const dialogRef = useRef<HTMLDialogElement>(null)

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
    const dialog = dialogRef.current
    if (!dialog) return
    if (previewTarget) {
      if (!dialog.open) dialog.showModal()
    } else if (dialog.open) {
      dialog.close()
    }
  }, [previewTarget])

  async function loadMore() {
    if (!cursor || loading) return
    setLoading(true)
    setError('')
    try {
      const qs = new URLSearchParams({ project_id: projectId, limit: '20', cursor })
      if (filter === 'unread') qs.set('unread_only', 'true')
      if (filter === 'focus') qs.set('focus_only', 'true')
      const page = await productRequest<NotificationPage>(`/notifications?${qs.toString()}`)
      setItems(prev => [...prev, ...page.items])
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

  async function syncLatest() {
    setSyncing(true)
    setError('')
    setNotice('')
    try {
      const created = await productRequest<NotificationItem | null>(
        `/projects/${projectId}/notifications/sync-latest`,
        'POST',
        {},
      )
      setNotice(
        created
          ? `Đã cập nhật nhật ký từ commit ${created.target_commit.slice(0, 8)}.`
          : 'Chưa có commit mới trên kho mã nguồn.',
      )
      notifyRefresh()
      setLoading(true)
      setRefreshTick(v => v + 1)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Chưa cập nhật được từ commit mới nhất.')
    } finally {
      setSyncing(false)
    }
  }

  async function markRead(id: string) {
    try {
      await productRequest(`/notifications/${id}/read`, 'POST', {})
      setItems(prev =>
        prev.map(item => (item.id === id ? { ...item, read_at: new Date().toISOString() } : item)),
      )
      notifyRefresh()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Chưa đánh dấu đã đọc được.')
    }
  }

  async function markAllRead() {
    try {
      await productRequest(`/notifications/read-all?project_id=${encodeURIComponent(projectId)}`, 'POST', {})
      const now = new Date().toISOString()
      setItems(prev => prev.map(item => ({ ...item, read_at: item.read_at ?? now })))
      notifyRefresh()
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Chưa đánh dấu đã đọc tất cả được.')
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
    if (!previewTarget || !preview || !agreed || aiGenerating) return
    setAiGenerating(true)
    setError('')
    try {
      const key = `digest_${previewTarget.id.replace(/-/g, '').slice(0, 16)}_${Date.now()}`
      const saved = await productRequest<AiSummary>(
        `/projects/${projectId}/notifications/${previewTarget.id}/ai-summary`,
        'POST',
        {
          context_hash: preview.context_hash,
          allow_metadata_egress: true,
          allow_excerpt_egress: false,
          idempotency_key: key,
        },
      )
      setItems(prev =>
        prev.map(item => (item.id === previewTarget.id ? { ...item, ai_summary: saved } : item)),
      )
      setNotice('Đã tạo và tự động lưu bản tóm tắt AI dùng chung cho toàn bộ thành viên dự án.')
      setPreviewTarget(null)
      setPreview(null)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Chưa tạo được bản tóm tắt AI.')
    } finally {
      setAiGenerating(false)
    }
  }

  const previewFiles = preview?.files ?? []
  const previewLimitations = preview?.limitations ?? []

  return (
    <section className="commit-feed" aria-label="Nhật ký thay đổi commit">
      <div className="commit-feed-toolbar">
        <div className="commit-feed-filters" role="group" aria-label="Lọc thông báo thay đổi">
          {(
            [
              ['all', 'Tất cả'],
              ['unread', 'Chưa đọc'],
              ['focus', 'Chạm vùng tôi phụ trách'],
            ] as const
          ).map(([id, label]) => (
            <button key={id} type="button" aria-pressed={filter === id} onClick={() => changeFilter(id)}>
              {label}
            </button>
          ))}
        </div>
        <div className="commit-feed-actions">
          <button type="button" disabled={syncing || archived} onClick={() => void syncLatest()}>
            {syncing ? 'Đang đọc commit mới nhất…' : 'Cập nhật từ commit mới nhất'}
          </button>
          {items.some(i => !i.read_at) && (
            <button type="button" onClick={() => void markAllRead()}>
              Đánh dấu đã đọc hết
            </button>
          )}
        </div>
      </div>

      {error && <FormNotice error>{error}</FormNotice>}
      {notice && <FormNotice>{notice}</FormNotice>}
      {loading && <p role="status">Đang tải nhật ký thay đổi…</p>}

      {!loading && items.length === 0 && (
        <div className="auth-card" style={{ padding: 20 }}>
          <h2 style={{ marginTop: 0, fontSize: 16 }}>Chưa có thẻ thay đổi nào</h2>
          <p className="muted" style={{ marginBottom: 12 }}>
            {filter === 'focus'
              ? 'Chưa có đợt commit nào chạm vào các thư mục bạn đang theo dõi. Bạn có thể cấu hình vùng phụ trách trong tab Thành viên.'
              : 'Mỗi khi có commit mới được đồng bộ từ GitHub, thẻ thay đổi sẽ xuất hiện tại đây cho toàn bộ thành viên. Bạn cũng có thể bấm “Cập nhật từ commit mới nhất” để tạo thẻ ngay.'}
          </p>
        </div>
      )}

      {items.map(item => {
        const diffParams = new URLSearchParams({
          section: 'explorer',
          mode: 'dependencies',
          commit: item.target_commit,
        })
        if (item.base_commit) diffParams.set('base', item.base_commit)
        const scopedParams = new URLSearchParams(diffParams)
        scopedParams.set('scope_mode', 'mine')
        const matchedPaths = item.matched_watch_paths ?? []
        const matchedFiles = item.matched_impact_files ?? []
        const affectedMembers = item.affected_members ?? []
        const areas = item.summary.areas ?? []
        const topSymbols = item.summary.top_symbols ?? []
        const unresolvedCount = item.summary.unresolved_clue_count ?? 0
        const changedFileCount = item.summary.changed_file_count ?? 0
        const directImpactCount = item.summary.direct_impact_count ?? 0
        const indirectImpactCount = item.summary.indirect_impact_count ?? 0
        const ai = item.ai_summary
        const aiAttention = ai?.attention_areas ?? []
        const aiChecks = ai?.suggested_checks ?? []
        const aiEvidence = ai?.evidence_paths ?? []
        const aiLimits = ai?.limitations ?? []

        return (
          <article
            key={item.id}
            className={`commit-card${item.read_at ? '' : ' is-unread'}${item.touches_my_scope ? ' is-focus' : ''}`}
          >
            <div className="commit-card-head">
              <div className="commit-authors">
                {item.authors.map((author, idx) => {
                  const badge = attributionBadge(author.attribution)
                  return (
                    <span className="commit-author-chip" key={`${author.user_id ?? author.github_login ?? idx}`}>
                      {author.avatar_url ? (
                        <img className="commit-author-avatar" src={author.avatar_url} alt="" />
                      ) : (
                        <span className="commit-author-avatar" aria-hidden="true">
                          {author.display_name.slice(0, 1).toUpperCase()}
                        </span>
                      )}
                      <strong>{author.display_name}</strong>
                      {author.github_login && <span className="muted">@{author.github_login}</span>}
                      <span className={`attribution-tag ${badge.cls}`}>{badge.label}</span>
                    </span>
                  )
                })}
              </div>
              <div className="commit-stats-row">
                {item.touches_my_scope && (
                  <span className="focus-badge">
                    Chạm vùng bạn phụ trách ({item.matched_reason === 'direct_change' ? 'Sửa trực tiếp' : 'Ảnh hưởng lan truyền'})
                  </span>
                )}
                <span className="stat-chip">Nhánh {item.branch}</span>
                <time dateTime={item.created_at}>{new Date(item.created_at).toLocaleString('vi-VN')}</time>
              </div>
            </div>

            {item.touches_my_scope && (matchedPaths.length > 0 || matchedFiles.length > 0) && (
              <p className="muted" style={{ margin: 0, fontSize: 13 }}>
                Khớp vùng theo dõi: <code>{matchedPaths.join(', ')}</code>
                {matchedFiles.length > 0 && (
                  <>
                    {' · '}File bị chạm: <code>{matchedFiles.slice(0, 3).map(p => p.split('/').pop()).join(', ')}</code>
                    {matchedFiles.length > 3 ? ` (+${matchedFiles.length - 3})` : ''}
                  </>
                )}
              </p>
            )}

            {affectedMembers.length > 0 && (
              <div className="commit-affected-strip" aria-label="Thành viên bị ảnh hưởng">
                <span className="commit-affected-label">Thành viên bị ảnh hưởng &amp; xác nhận 2 chiều:</span>
                <div className="commit-affected-list">
                  {affectedMembers.map(member => (
                    <span key={member.user_id} className="commit-affected-chip">
                      <strong>{member.github_login ? `@${member.github_login}` : member.display_name}</strong>
                      {(member.matched_watch_paths?.length ?? 0) > 0 && (
                        <code>{member.matched_watch_paths![0]}</code>
                      )}
                      {member.ack_status === 'verified_safe' ? (
                        <span className="ack-pill is-safe">✓ Đã kiểm tra an toàn</span>
                      ) : member.ack_status === 'needs_discussion' ? (
                        <span className="ack-pill is-issue" title={member.ack_note || undefined}>
                          ⚠ Cần trao đổi{member.ack_note ? `: “${member.ack_note.slice(0, 40)}”` : ''}
                        </span>
                      ) : (
                        <span className="ack-pill is-pending">● Chờ kiểm tra</span>
                      )}
                    </span>
                  ))}
                </div>
              </div>
            )}

            <ul className="commit-messages-list">
              {item.commits.map(c => (
                <li key={c.sha}>
                  <code>{c.sha.slice(0, 8)}</code>
                  <span>{c.message || 'Không có mô tả commit'}</span>
                  <span className="muted">· {c.author.display_name}</span>
                </li>
              ))}
            </ul>

            <div className="commit-stats-row">
              <span className="stat-chip">{changedFileCount} file thay đổi</span>
              {item.summary.total_added_lines !== null && item.summary.total_added_lines !== undefined && (
                <span className="stat-chip is-add">+{item.summary.total_added_lines} dòng</span>
              )}
              {item.summary.total_removed_lines !== null && item.summary.total_removed_lines !== undefined && (
                <span className="stat-chip is-del">-{item.summary.total_removed_lines} dòng</span>
              )}
              <span className="stat-chip">Ảnh hưởng trực tiếp: {directImpactCount}</span>
              <span className="stat-chip">Ảnh hưởng gián tiếp: {indirectImpactCount}</span>
              {unresolvedCount > 0 && (
                <span className="stat-chip">Manh mối chưa giải: {unresolvedCount}</span>
              )}
            </div>

            {areas.length > 0 && (
              <div className="commit-chips-row" aria-label="Các khu vực thay đổi">
                {areas.map(area => (
                  <span className="commit-area-chip" key={area.area}>
                    <strong>{area.area}</strong>: {area.file_count} file
                  </span>
                ))}
              </div>
            )}

            {topSymbols.length > 0 && (
              <div className="commit-chips-row" aria-label="Hàm và lớp thay đổi nổi bật">
                {topSymbols.slice(0, 8).map((sym, i) => (
                  <span className="commit-area-chip" key={`${sym.path}:${sym.name}:${i}`}>
                    <code>{sym.name}</code> <span className="muted">({sym.kind})</span>
                  </span>
                ))}
              </div>
            )}

            {ai ? (
              <section className="commit-ai-box" aria-label="Tóm tắt AI dùng chung">
                <div className="commit-ai-meta">
                  <strong>Tóm tắt AI dùng chung (tự động lưu)</strong>
                  <span>
                    {ai.provider} · {ai.model}
                  </span>
                </div>
                <h3>{ai.headline}</h3>
                {ai.what_changed.length > 0 && (
                  <>
                    <h4>Những gì đã thay đổi</h4>
                    <ul>
                      {ai.what_changed.map((line, i) => (
                        <li key={i}>{line}</li>
                      ))}
                    </ul>
                  </>
                )}
                {aiAttention.length > 0 && (
                  <>
                    <h4>Khu vực cần chú ý</h4>
                    <ul>
                      {aiAttention.map((line, i) => (
                        <li key={i}>{line}</li>
                      ))}
                    </ul>
                  </>
                )}
                {aiChecks.length > 0 && (
                  <>
                    <h4>Gợi ý kiểm thử hồi quy</h4>
                    <ul>
                      {aiChecks.map((line, i) => (
                        <li key={i}>{line}</li>
                      ))}
                    </ul>
                  </>
                )}
                {aiEvidence.length > 0 && (
                  <p className="muted" style={{ margin: 0, fontSize: 12 }}>
                    File bằng chứng: {aiEvidence.join(', ')}
                  </p>
                )}
                {aiLimits.length > 0 && (
                  <p className="muted" style={{ margin: 0, fontSize: 12 }}>
                    Lưu ý: {aiLimits.join(' ')}
                  </p>
                )}
              </section>
            ) : role === 'owner' && !archived ? (
              <div>
                <button type="button" onClick={() => void openAiPreview(item)}>
                  Tóm tắt đợt commit bằng AI (tự động lưu cho cả nhóm)
                </button>
              </div>
            ) : (
              <p className="muted" style={{ margin: 0, fontSize: 12 }}>
                Chủ dự án có thể tạo bản tóm tắt AI dùng chung cho đợt commit này.
              </p>
            )}

            <div className="commit-card-footer">
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, alignItems: 'center' }}>
                {item.touches_my_scope && (
                  <Link className="primary-button" to={`/app/projects/${projectId}?${scopedParams.toString()}`}>
                    🎯 Kiểm tra vùng của tôi →
                  </Link>
                )}
                <Link className="secondary-action" to={`/app/projects/${projectId}?${diffParams.toString()}`}>
                  Xem chi tiết diff &amp; sơ đồ ảnh hưởng →
                </Link>
              </div>
              {!item.read_at ? (
                <button type="button" onClick={() => void markRead(item.id)}>
                  Đánh dấu đã đọc
                </button>
              ) : (
                <span className="muted" style={{ fontSize: 12 }}>
                  Đã đọc
                </span>
              )}
            </div>
          </article>
        )
      })}

      {cursor && (
        <button type="button" disabled={loading} onClick={() => void loadMore()}>
          Tải thêm nhật ký
        </button>
      )}

      <dialog
        ref={dialogRef}
        className="commit-ai-consent-dialog"
        aria-label="Xác nhận gửi tóm tắt cấu trúc cho AI"
        onCancel={e => {
          e.preventDefault()
          if (!aiGenerating) setPreviewTarget(null)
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
                disabled={aiGenerating}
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
                disabled={!agreed || aiGenerating}
                onClick={() => void confirmAiSummary()}
              >
                {aiGenerating ? 'Đang tạo và tự động lưu…' : 'Tạo & tự động lưu bản tóm tắt'}
              </button>
              <button type="button" disabled={aiGenerating} onClick={() => setPreviewTarget(null)}>
                Hủy
              </button>
            </div>
          </div>
        )}
      </dialog>
    </section>
  )
}
