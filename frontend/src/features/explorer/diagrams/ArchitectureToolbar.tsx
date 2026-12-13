import { useEffect, useMemo, useRef, useState } from 'react'

export interface ToolbarOption {
  id: string
  label: string
  shortLabel?: string
  description?: string
  badge?: string
}

export interface ArchitectureVersionInfo {
  originBadge: string | null
  isAiOrigin: boolean
  branchName: string
  commitSha: string
  commitMessage?: string
  statusText: string
  commitTimeText?: string
  createdTimeText?: string
}

type PopoverKey = 'view' | 'group' | 'version' | 'help'

function trackOptionSpotlight(event: React.MouseEvent<HTMLButtonElement>) {
  const rect = event.currentTarget.getBoundingClientRect()
  event.currentTarget.style.setProperty('--mx', `${event.clientX - rect.left}px`)
  event.currentTarget.style.setProperty('--my', `${event.clientY - rect.top}px`)
}

function ChevronSvg() {
  return (
    <svg className="sr-arch-chevron" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="m6 9 6 6 6-6" />
    </svg>
  )
}

function CheckSvg() {
  return (
    <svg className="sr-arch-check" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <polyline points="20 6 9 17 4 12" />
    </svg>
  )
}

function SearchSvg() {
  return (
    <svg className="sr-arch-pop-search-ico" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <circle cx="11" cy="11" r="8" />
      <path d="m21 21-4.3-4.3" />
    </svg>
  )
}

export function ArchitectureToolbar({
  views,
  activeViewId,
  defaultViewId,
  groups,
  activeGroupId,
  versionInfo,
  viewDescription,
  updateTrigger,
  onSelectView,
  onSelectGroup,
  onResetAll,
  onOpenProjector,
}: {
  views: ToolbarOption[]
  activeViewId: string
  defaultViewId: string
  groups: ToolbarOption[]
  activeGroupId: string
  versionInfo: ArchitectureVersionInfo
  viewDescription: string
  updateTrigger?: { disabled: boolean; onUpdate: () => void }
  onSelectView: (id: string) => void
  onSelectGroup: (id: string) => void
  onResetAll: () => void
  onOpenProjector?: () => void
}) {
  const [openKey, setOpenKey] = useState<PopoverKey | null>(null)
  const [groupQuery, setGroupQuery] = useState('')
  const [copiedSha, setCopiedSha] = useState(false)

  const toolbarRef = useRef<HTMLDivElement | null>(null)
  const groupInputRef = useRef<HTMLInputElement | null>(null)

  useEffect(() => {
    if (!openKey) return
    const onOutside = (event: MouseEvent) => {
      if (toolbarRef.current && !toolbarRef.current.contains(event.target as Node)) {
        setOpenKey(null)
      }
    }
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setOpenKey(null)
    }
    document.addEventListener('click', onOutside)
    window.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('click', onOutside)
      window.removeEventListener('keydown', onKey)
    }
  }, [openKey])

  function togglePopover(key: PopoverKey) {
    setOpenKey(prev => {
      const next = prev === key ? null : key
      if (next === 'group') window.setTimeout(() => groupInputRef.current?.focus(), 40)
      return next
    })
  }

  const activeView = views.find(v => v.id === activeViewId) ?? views[0]
  const activeGroup = groups.find(g => g.id === activeGroupId)

  const isViewFiltered = Boolean(activeViewId && activeViewId !== defaultViewId)
  const isGroupFiltered = Boolean(activeGroupId)
  const hasAnyFilter = isViewFiltered || isGroupFiltered

  const filteredGroups = useMemo(() => {
    const q = groupQuery.trim().toLowerCase()
    const allOpt: ToolbarOption = {
      id: '',
      label: 'Tất cả service trong góc nhìn',
      shortLabel: 'Tất cả',
      description: `${groups.length} thành phần`,
    }
    const list = [allOpt, ...groups]
    if (!q) return list
    return list.filter(item => item.label.toLowerCase().includes(q) || (item.description ?? '').toLowerCase().includes(q))
  }, [groups, groupQuery])

  function copyCommit() {
    if (typeof navigator !== 'undefined' && navigator.clipboard) {
      void navigator.clipboard.writeText(versionInfo.commitSha).catch(() => {})
    }
    setCopiedSha(true)
    window.setTimeout(() => setCopiedSha(false), 1500)
  }

  return (
    <div className="sr-arch-toolbar" ref={toolbarRef} role="toolbar" aria-label="Bộ lọc sơ đồ kiến trúc">
      {/* LEFT: Góc nhìn + Service + Reset */}
      <div className="sr-arch-tb-left">
        {/* 1. Góc nhìn */}
        <div className="sr-arch-dd-wrap">
          <button
            type="button"
            className={`sr-arch-trigger${isViewFiltered ? ' is-filtered' : ''}${openKey === 'view' ? ' is-open' : ''}`}
            aria-label="Góc nhìn"
            aria-haspopup="listbox"
            aria-expanded={openKey === 'view'}
            onClick={() => togglePopover('view')}
          >
            <svg className="sr-arch-trig-ico" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <polygon points="12 2 2 7 12 12 22 7 12 2" />
              <polyline points="2 17 12 22 22 17" />
              <polyline points="2 12 12 17 22 12" />
            </svg>
            <span className="sr-arch-trig-lbl">Góc nhìn</span>
            <span className="sr-arch-trig-val">{activeView?.shortLabel ?? activeView?.label ?? 'Tổng quan'}</span>
            {isViewFiltered && <span className="sr-arch-active-dot" aria-hidden="true" />}
            <ChevronSvg />
          </button>

          <div className={`sr-arch-popover${openKey === 'view' ? ' is-open' : ''}`} role="listbox" aria-label="Chọn góc nhìn sơ đồ">
            <div className="sr-arch-pop-head">Chọn góc nhìn sơ đồ</div>
            <div className="sr-arch-pop-list">
              {views.map(opt => {
                const selected = opt.id === activeViewId
                return (
                  <button
                    key={opt.id}
                    type="button"
                    role="option"
                    aria-selected={selected}
                    className={`sr-arch-opt${selected ? ' is-active' : ''}`}
                    onMouseMove={trackOptionSpotlight}
                    onClick={() => {
                      onSelectView(opt.id)
                      setOpenKey(null)
                    }}
                  >
                    <div className="sr-arch-opt-text">
                      <div className="sr-arch-opt-title-row">
                        <span>{opt.label}</span>
                        {opt.badge && <span className="sr-arch-opt-badge">{opt.badge}</span>}
                      </div>
                      {opt.description && <small>{opt.description}</small>}
                    </div>
                    <span className="sr-arch-opt-check">{selected && <CheckSvg />}</span>
                  </button>
                )
              })}
            </div>
          </div>
        </div>

        {/* 2. Chọn Service để focus luồng */}
        <div className="sr-arch-dd-wrap">
          <button
            type="button"
            className={`sr-arch-trigger${isGroupFiltered ? ' is-filtered' : ''}${openKey === 'group' ? ' is-open' : ''}`}
            aria-label="Chọn service để focus"
            aria-haspopup="listbox"
            aria-expanded={openKey === 'group'}
            onClick={() => togglePopover('group')}
          >
            <svg className="sr-arch-trig-ico" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <rect x="3" y="3" width="7" height="7" rx="1" />
              <rect x="14" y="3" width="7" height="7" rx="1" />
              <rect x="3" y="14" width="7" height="7" rx="1" />
              <rect x="14" y="14" width="7" height="7" rx="1" />
            </svg>
            <span className="sr-arch-trig-lbl">Service</span>
            <span className="sr-arch-trig-val">{activeGroup?.shortLabel ?? activeGroup?.label ?? 'Tất cả'}</span>
            {isGroupFiltered && <span className="sr-arch-active-dot" aria-hidden="true" />}
            <ChevronSvg />
          </button>

          <div className={`sr-arch-popover is-searchable${openKey === 'group' ? ' is-open' : ''}`} role="region" aria-label="Chọn service để focus luồng">
            <div className="sr-arch-pop-search">
              <SearchSvg />
              <input
                ref={groupInputRef}
                type="text"
                aria-label="Tìm service"
                value={groupQuery}
                onChange={e => setGroupQuery(e.target.value)}
                placeholder="Tìm service, database, external..."
              />
            </div>
            <div className="sr-arch-pop-list is-scroll" role="listbox">
              {filteredGroups.length === 0 ? (
                <div className="sr-arch-pop-empty">Không tìm thấy service phù hợp.</div>
              ) : (
                filteredGroups.map(opt => {
                  const selected = opt.id === activeGroupId
                  return (
                    <button
                      key={opt.id || '__all__'}
                      type="button"
                      role="option"
                      aria-selected={selected}
                      className={`sr-arch-opt${selected ? ' is-active' : ''}`}
                      onMouseMove={trackOptionSpotlight}
                      onClick={() => {
                        onSelectGroup(opt.id)
                        setOpenKey(null)
                      }}
                    >
                      <div className="sr-arch-opt-text">
                        <div className="sr-arch-opt-title-row">
                          <span>{opt.label}</span>
                        </div>
                        {opt.description && <small>{opt.description}</small>}
                      </div>
                      <span className="sr-arch-opt-check">{selected && <CheckSvg />}</span>
                    </button>
                  )
                })
              )}
            </div>
          </div>
        </div>

        {/* Smooth Reset Button */}
        <div className={`sr-arch-reset-wrap${hasAnyFilter ? ' is-visible' : ''}`}>
          <button
            type="button"
            className="sr-arch-reset-btn"
            tabIndex={hasAnyFilter ? 0 : -1}
            onClick={() => {
              setGroupQuery('')
              setOpenKey(null)
              onResetAll()
            }}
          >
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" />
              <path d="M3 3v5h5" />
            </svg>
            <span>Đặt lại</span>
          </button>
        </div>

        {updateTrigger && (
          <button
            type="button"
            className="sr-arch-update-btn"
            disabled={updateTrigger.disabled}
            onClick={updateTrigger.onUpdate}
          >
            Cập nhật sơ đồ mới
          </button>
        )}
      </div>

      {/* RIGHT: Projector Mode + Version Info Pill + Help (?) */}
      <div className="sr-arch-tb-right">
        {onOpenProjector && (
          <button
            type="button"
            className="sr-arch-projector-btn"
            title="Mở toàn màn hình trình chiếu (Sáng / Dark tương phản cao)"
            onClick={() => {
              setOpenKey(null)
              onOpenProjector()
            }}
          >
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="M15 3h6v6" />
              <path d="M9 21H3v-6" />
              <path d="m21 3-7 7" />
              <path d="m3 21 7-7" />
            </svg>
            <span>Trình chiếu</span>
          </button>
        )}

        <span className="sr-arch-tb-sep" aria-hidden="true" />

        {/* Version Info Pill */}
        <div className="sr-arch-dd-wrap">
          <button
            type="button"
            className={`sr-arch-pill-btn${openKey === 'version' ? ' is-open' : ''}`}
            aria-expanded={openKey === 'version'}
            onClick={() => togglePopover('version')}
          >
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <line x1="6" y1="3" x2="6" y2="15" />
              <circle cx="18" cy="6" r="3" />
              <circle cx="6" cy="18" r="3" />
              <path d="M18 9a9 9 0 0 1-9 9" />
            </svg>
            <span className="sr-arch-mono">
              {versionInfo.branchName} · {versionInfo.commitSha.slice(0, 7)}
            </span>
          </button>

          <div className={`sr-arch-popover is-right is-info${openKey === 'version' ? ' is-open' : ''}`}>
            {versionInfo.originBadge && (
              <div className="sr-arch-ver-row">
                <span className="sr-arch-ver-lbl">Nguồn dữ liệu</span>
                <span className={`sr-arch-origin-pill${versionInfo.isAiOrigin ? ' is-ai' : ''}`}>
                  {versionInfo.originBadge}
                </span>
              </div>
            )}
            <div className="sr-arch-ver-sep" />
            <div className="sr-arch-ver-row">
              <span className="sr-arch-ver-lbl">Nhánh</span>
              <code className="sr-arch-ver-val">{versionInfo.branchName}</code>
            </div>
            <div className="sr-arch-ver-row">
              <span className="sr-arch-ver-lbl">Commit</span>
              <button
                type="button"
                className={`sr-arch-copy-sha${copiedSha ? ' is-copied' : ''}`}
                title={versionInfo.commitSha}
                onClick={copyCommit}
              >
                <span>{copiedSha ? '✓ Đã chép' : versionInfo.commitSha.slice(0, 10)}</span>
                {!copiedSha && (
                  <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
                    <rect x="9" y="9" width="13" height="13" rx="2" ry="2" />
                    <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" />
                  </svg>
                )}
              </button>
            </div>
            {versionInfo.statusText && (
              <div className="sr-arch-ver-note">{versionInfo.statusText}</div>
            )}
            {versionInfo.commitMessage && (
              <div className="sr-arch-ver-note">{versionInfo.commitMessage}</div>
            )}
            {versionInfo.createdTimeText && (
              <div className="sr-arch-ver-row">
                <span className="sr-arch-ver-lbl">Cập nhật lúc</span>
                <span className="sr-arch-ver-time">{versionInfo.createdTimeText}</span>
              </div>
            )}
          </div>
        </div>

        {/* c) Help (?) Button */}
        <div className="sr-arch-dd-wrap">
          <button
            type="button"
            className={`sr-arch-help-btn${openKey === 'help' ? ' is-open' : ''}`}
            title="Hướng dẫn đọc sơ đồ"
            aria-label="Hướng dẫn đọc sơ đồ"
            aria-expanded={openKey === 'help'}
            onClick={() => togglePopover('help')}
          >
            ?
          </button>

          <div className={`sr-arch-popover is-right is-info${openKey === 'help' ? ' is-open' : ''}`}>
            <div className="sr-arch-info-head">
              <strong>Hướng dẫn đọc sơ đồ</strong>
            </div>
            <p className="sr-arch-info-desc">
              {viewDescription ? `${viewDescription} · ` : ''}
              Hiển thị đầy đủ <strong>Gateway / Nginx / ALB, Service, Cache, Database và Event Bus</strong>. Bấm trực tiếp vào từng ô hoặc đường nối để xem giao thức &amp; bằng chứng dòng mã nguồn; chọn <strong>Luồng</strong> để làm nổi bật đường đi End-to-End.
            </p>
            <ul className="sr-arch-help-legend">
              <li><strong>Nét liền xám:</strong> gọi trực tiếp, đọc/ghi DB/Cache hoặc hàng đợi (từ mã nguồn).</li>
              <li><strong>Nét đứt tím:</strong> liên kết cấu hình, triển khai (Docker/env/dịch vụ ngoài) hoặc AI suy luận.</li>
              <li><strong>Nét đứt hồng:</strong> luồng xác thực &amp; phân quyền (OAuth, JWT, Session).</li>
              <li><strong>Nét liền xanh ngọc:</strong> luồng đang chọn hoặc đường nối được nhấn mạnh.</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  )
}
