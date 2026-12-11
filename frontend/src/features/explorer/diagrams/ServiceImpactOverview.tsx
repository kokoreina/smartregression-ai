import { useMemo, useState } from 'react'
import {
  Background,
  MarkerType,
  Position,
  ReactFlow,
  type Edge,
  type Node,
} from '@xyflow/react'
import type { components } from '../../../types/generated'
import { productRequest } from '../../auth/authClient'
import { FormNotice } from '../../auth/AuthViews'
import './serviceImpactOverview.css'

export type CommitServiceImpactOverview = components['schemas']['CommitServiceImpactOverview']
export type ServiceOverviewAiSummary = components['schemas']['ServiceOverviewAiSummary']

const categoryLabel = (cat: string): string => {
  switch (cat.toLowerCase()) {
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

const riskLabel: Record<'high' | 'medium' | 'low', string> = {
  high: 'Rủi ro cao',
  medium: 'Rủi ro trung bình',
  low: 'Rủi ro thấp',
}

export function ServiceImpactOverview({
  project,
  overview,
  loading,
  archived,
  onAiSaved,
  onInspectServiceFiles,
}: {
  project: string
  overview: CommitServiceImpactOverview | null
  loading: boolean
  archived: boolean
  onAiSaved: (saved: ServiceOverviewAiSummary) => void
  onInspectServiceFiles: (filterPrefix: string, firstFile?: string) => void
}) {
  const [aiBusy, setAiBusy] = useState(false)
  const [aiError, setAiError] = useState('')
  const [hoveredNodeId, setHoveredNodeId] = useState<string | null>(null)
  const [focusedServiceId, setFocusedServiceId] = useState<string | null>(null)

  const aiSummary = overview?.ai_summary ?? null
  const aiByService = useMemo(() => {
    const map = new Map<string, NonNullable<ServiceOverviewAiSummary['service_summaries']>[number]>()
    for (const item of aiSummary?.service_summaries ?? []) {
      map.set(item.service_label.toLowerCase(), item)
    }
    return map
  }, [aiSummary])

  const callers = useMemo(
    () => (overview?.cross_service_impacts ?? []).filter(item => item.role === 'caller'),
    [overview],
  )
  const dependencies = useMemo(
    () => (overview?.cross_service_impacts ?? []).filter(item => item.role === 'dependency'),
    [overview],
  )

  const allAffectedOwners = useMemo(() => {
    const set = new Set<string>()
    for (const s of overview?.changed_services ?? []) {
      for (const n of s.owner_names ?? []) set.add(n)
    }
    for (const c of overview?.cross_service_impacts ?? []) {
      for (const n of c.owner_names ?? []) set.add(n)
    }
    return [...set]
  }, [overview])

  const { flowNodes, flowEdges, canvasHeight } = useMemo(() => {
    const rawNodes = overview?.graph_nodes ?? []
    const rawEdges = overview?.graph_edges ?? []
    if (!rawNodes.length) {
      return { flowNodes: [] as Node[], flowEdges: [] as Edge[], canvasHeight: 220 }
    }

    const colCaller = rawNodes.filter(n => n.status === 'caller')
    const colChanged = rawNodes.filter(n => n.status === 'changed')
    const colDep = rawNodes.filter(n => n.status === 'dependency')

    const columns: Array<{ key: string; items: typeof rawNodes }> = []
    if (colCaller.length) columns.push({ key: 'caller', items: colCaller })
    if (colChanged.length) columns.push({ key: 'changed', items: colChanged })
    if (colDep.length) columns.push({ key: 'dependency', items: colDep })

    const xGap = 320
    const yGap = 112
    const maxColLen = Math.max(...columns.map(c => c.items.length), 1)
    const totalH = Math.max(240, maxColLen * yGap + 60)

    const connectedToHover = new Set<string>()
    if (hoveredNodeId) {
      connectedToHover.add(hoveredNodeId)
      for (const e of rawEdges) {
        if (e.source === hoveredNodeId) connectedToHover.add(e.target)
        if (e.target === hoveredNodeId) connectedToHover.add(e.source)
      }
    }

    const nodes: Node[] = []
    columns.forEach((col, colIdx) => {
      const colHeight = (col.items.length - 1) * yGap + 78
      const startY = Math.max(24, (totalH - colHeight) / 2)
      col.items.forEach((item, rowIdx) => {
        const dimmed = Boolean(hoveredNodeId && !connectedToHover.has(item.id))
        const isSelected = focusedServiceId === item.id
        const statusText =
          item.status === 'changed'
            ? `Sửa ${item.changed_file_count ?? 0} file`
            : item.status === 'caller'
              ? 'Gọi vào service sửa'
              : 'DB / Hạ tầng liên quan'
        nodes.push({
          id: item.id,
          position: { x: 24 + colIdx * xGap, y: startY + rowIdx * yGap },
          sourcePosition: Position.Right,
          targetPosition: Position.Left,
          draggable: false,
          selectable: true,
          className: `sio-flow-node is-${item.status}${dimmed ? ' is-dimmed' : ''}${isSelected ? ' is-focused' : ''}`,
          data: {
            label: (
              <div className="sio-flow-card">
                <div className="sio-flow-card-head">
                  <span className={`sio-status-dot is-${item.status}`} />
                  <strong>{item.label}</strong>
                </div>
                <div className="sio-flow-card-sub">
                  <span>{categoryLabel(item.category)}</span>
                  <span>·</span>
                  <span>{statusText}</span>
                </div>
              </div>
            ),
          },
        })
      })
    })

    const edges: Edge[] = rawEdges.map(edge => {
      const active = !hoveredNodeId || edge.source === hoveredNodeId || edge.target === hoveredNodeId
      const stroke =
        edge.relation === 'calls_changed'
          ? '#f59e0b'
          : edge.relation === 'changed_to_changed'
            ? '#f87171'
            : '#a78bfa'
      return {
        id: edge.id,
        source: edge.source,
        target: edge.target,
        type: 'smoothstep',
        animated: edge.relation === 'calls_changed' && active,
        label: edge.protocol || undefined,
        style: {
          stroke,
          strokeWidth: active ? 2.1 : 1.2,
          opacity: active ? 0.95 : 0.16,
        },
        labelStyle: {
          fill: '#e2e8f0',
          fontSize: 11,
          fontWeight: 600,
          opacity: active ? 1 : 0.18,
        },
        labelBgStyle: {
          fill: '#0f172a',
          fillOpacity: active ? 0.92 : 0.25,
        },
        labelBgPadding: [6, 3] as [number, number],
        labelBgBorderRadius: 4,
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color: stroke,
          width: 16,
          height: 16,
        },
      }
    })

    return { flowNodes: nodes, flowEdges: edges, canvasHeight: Math.min(520, totalH + 30) }
  }, [overview, hoveredNodeId, focusedServiceId])

  async function requestAiSummary() {
    if (!overview || aiBusy || archived) return
    setAiBusy(true)
    setAiError('')
    try {
      const generated = await productRequest<ServiceOverviewAiSummary>(
        `/projects/${project}/changes/service-overview/ai-summary`,
        'POST',
        {
          commit: overview.target_commit,
          ...(overview.base_commit ? { base: overview.base_commit } : {}),
          idempotency_key: `svc-ov-${crypto.randomUUID().replace(/-/g, '').slice(0, 24)}`,
        },
      )
      onAiSaved(generated)
    } catch (cause) {
      setAiError(cause instanceof Error ? cause.message : 'Chưa tạo được bản tóm tắt AI theo Service.')
    } finally {
      setAiBusy(false)
    }
  }

  function handleNodeClick(serviceId: string) {
    setFocusedServiceId(serviceId)
    const target = document.getElementById(`sio-card-${serviceId}`)
    if (target) {
      target.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
    }
  }

  if (loading && !overview) {
    return (
      <div className="sio-loading" role="status">
        Đang tổng hợp ảnh hưởng tổng quát theo Service…
      </div>
    )
  }

  if (!overview) {
    return (
      <div className="sio-empty">
        Chưa có dữ liệu tổng quát cấp Service cho commit này. Bạn có thể chuyển sang chế độ «Chi tiết theo File».
      </div>
    )
  }

  const changedServices = overview.changed_services ?? []
  const unaffected = overview.unaffected_services ?? []

  return (
    <div className="sio-shell">
      {/* 1. Blast Radius KPI & 1-Click AI Summary Header */}
      <section className="sio-hero" aria-label="Tổng quan vùng ảnh hưởng cấp Service">
        <div className="sio-hero-top">
          <div className="sio-kpis">
            <div className="sio-kpi is-changed">
              <strong>{changedServices.length}</strong>
              <span>Service có code thay đổi</span>
            </div>
            <div className="sio-kpi is-caller">
              <strong>{callers.length}</strong>
              <span>Service bị ảnh hưởng chéo</span>
            </div>
            <div className="sio-kpi is-dep">
              <strong>{dependencies.length}</strong>
              <span>DB / Hạ tầng liên quan</span>
            </div>
            <div className="sio-kpi is-safe">
              <strong>{unaffected.length}</strong>
              <span>Service không bị ảnh hưởng</span>
            </div>
          </div>

          <div className="sio-ai-cta">
            {aiSummary ? (
              <span className="sio-ai-saved-badge">
                ✨ Đã lưu tóm tắt AI ({aiSummary.provider})
              </span>
            ) : (
              <button
                type="button"
                className="sio-ai-btn"
                disabled={aiBusy || archived || changedServices.length === 0}
                onClick={() => void requestAiSummary()}
              >
                {aiBusy ? 'Đang tạo tóm tắt AI theo Service…' : '✨ AI tóm tắt nhanh theo Service'}
              </button>
            )}
          </div>
        </div>

        {allAffectedOwners.length > 0 && (
          <div className="sio-owners-strip">
            <span className="sio-owners-label">Thành viên phụ trách liên quan:</span>
            {allAffectedOwners.map(name => (
              <span key={name} className="sio-owner-chip">
                {name}
              </span>
            ))}
          </div>
        )}

        {(overview.limitations?.length ?? 0) > 0 && (
          <div className="sio-limitations">
            {overview.limitations!.map((lim, idx) => (
              <p key={idx}>ℹ {lim}</p>
            ))}
          </div>
        )}

        {aiError && <FormNotice error>{aiError}</FormNotice>}

        {aiSummary && (
          <article className="sio-ai-panel" aria-label="Tóm tắt tổng quát theo Service từ AI">
            <div className="sio-ai-panel-head">
              <div className="sio-ai-title-row">
                <span className={`sio-risk-pill is-${aiSummary.overall_risk}`}>
                  {riskLabel[aiSummary.overall_risk]}
                </span>
                <h3>{aiSummary.headline}</h3>
              </div>
              <span className="sio-ai-meta">
                {aiSummary.provider} · {aiSummary.model} · Lưu dùng chung cho cả nhóm
              </span>
            </div>
            <p className="sio-ai-risk-reason">{aiSummary.risk_reason}</p>
            {(aiSummary.recommended_checks?.length ?? 0) > 0 && (
              <div className="sio-ai-checks">
                <strong>Luồng nghiệp vụ / kiểm thử nên ưu tiên kiểm tra:</strong>
                <ul>
                  {aiSummary.recommended_checks!.map((chk, idx) => (
                    <li key={idx}>{chk}</li>
                  ))}
                </ul>
              </div>
            )}
          </article>
        )}
      </section>

      {/* 2. Blast Radius Mini-Graph (Service-to-Service) */}
      {flowNodes.length > 0 && (
        <section className="sio-graph-card" aria-label="Sơ đồ vùng ảnh hưởng cấp Service">
          <div className="sio-section-head">
            <div>
              <h3>Sơ đồ vùng ảnh hưởng cấp Service</h3>
              <p>
                Chỉ hiển thị các service liên quan tới commit này (rê chuột để làm sáng luồng, bấm vào service để nhảy xuống thẻ tóm tắt bên dưới).
              </p>
            </div>
            <div className="sio-graph-legend">
              <span className="sio-legend-item">
                <i className="sio-status-dot is-caller" /> Gọi vào service sửa
              </span>
              <span className="sio-legend-item">
                <i className="sio-status-dot is-changed" /> Service có code thay đổi
              </span>
              <span className="sio-legend-item">
                <i className="sio-status-dot is-dependency" /> DB / Queue liên quan
              </span>
            </div>
          </div>

          <div className="sio-flow-wrap" style={{ height: `${canvasHeight}px` }}>
            <ReactFlow
              nodes={flowNodes}
              edges={flowEdges}
              fitView
              fitViewOptions={{ padding: 0.2 }}
              proOptions={{ hideAttribution: true }}
              nodesDraggable={false}
              nodesConnectable={false}
              elementsSelectable
              panOnDrag
              zoomOnScroll={false}
              onNodeMouseEnter={(_evt, node) => setHoveredNodeId(node.id)}
              onNodeMouseLeave={() => setHoveredNodeId(null)}
              onNodeClick={(_evt, node) => handleNodeClick(node.id)}
            >
              <Background color="rgba(148, 163, 184, 0.14)" gap={20} size={1} />
            </ReactFlow>
          </div>
        </section>
      )}

      {/* 3. Changed Services Summary Cards */}
      <section className="sio-group" aria-label="Danh sách Service có mã nguồn thay đổi">
        <div className="sio-section-head">
          <div>
            <h3>1. Service có mã nguồn thay đổi ({changedServices.length})</h3>
            <p>Tóm tắt nhanh commit đã sửa gì bên trong từng service và tác động ra các service khác.</p>
          </div>
        </div>

        <div className="sio-cards-grid">
          {changedServices.map(svc => {
            const aiItem = aiByService.get(svc.label.toLowerCase())
            const isFocused = focusedServiceId === svc.id
            return (
              <article
                key={svc.id}
                id={`sio-card-${svc.id}`}
                className={`sio-service-card is-changed${isFocused ? ' is-focused' : ''}`}
              >
                <div className="sio-card-head">
                  <div className="sio-card-title">
                    <span className="sio-status-dot is-changed" />
                    <h4>{svc.label}</h4>
                    <span className="sio-cat-pill">{categoryLabel(svc.category)}</span>
                    {svc.technology && <span className="sio-tech-pill">{svc.technology}</span>}
                  </div>
                  <div className="sio-card-delta">
                    <span className="sio-file-badge">{svc.changed_file_count} file</span>
                    <span className="sio-lines-badge">
                      +{svc.added_lines ?? 0} / −{svc.removed_lines ?? 0}
                    </span>
                  </div>
                </div>

                {(svc.owner_names?.length ?? 0) > 0 && (
                  <div className="sio-card-owners">
                    <span>Phụ trách:</span>
                    {svc.owner_names!.map(name => (
                      <strong key={name}>{name}</strong>
                    ))}
                  </div>
                )}

                {(svc.touched_layers?.length ?? 0) > 0 && (
                  <div className="sio-layer-row">
                    {svc.touched_layers!.map(layer => (
                      <span key={layer} className="sio-layer-pill">
                        {layer}
                      </span>
                    ))}
                  </div>
                )}

                <div className="sio-card-body">
                  <div className="sio-block">
                    <strong>Đã thay đổi gì:</strong>
                    <p>{aiItem ? aiItem.what_changed : svc.what_changed_summary}</p>
                    {aiItem && (
                      <p className="sio-static-sub">Bằng chứng tĩnh: {svc.what_changed_summary}</p>
                    )}
                  </div>

                  <div className="sio-block">
                    <strong>Ảnh hưởng ra sao:</strong>
                    {aiItem && <p>{aiItem.impact_summary}</p>}
                    <ul className="sio-impact-bullets">
                      <li>
                        Nội bộ <code>{svc.label}</code>: <strong>{svc.internal_direct_count ?? 0}</strong> file trực tiếp
                        {(svc.internal_indirect_count ?? 0) > 0 && (
                          <> · <strong>{svc.internal_indirect_count}</strong> file gián tiếp</>
                        )}.
                      </li>
                      {(svc.upstream_callers?.length ?? 0) > 0 ? (
                        <li>
                          Service khác đang gọi vào: <strong>{svc.upstream_callers!.join(', ')}</strong>.
                        </li>
                      ) : (
                        <li>Chưa ghi nhận service khác gọi trực tiếp vào trên sơ đồ kiến trúc.</li>
                      )}
                      {(svc.downstream_dependencies?.length ?? 0) > 0 && (
                        <li>
                          DB / Hạ tầng liên quan: <strong>{svc.downstream_dependencies!.join(', ')}</strong>.
                        </li>
                      )}
                    </ul>
                    {aiItem?.who_should_care && (
                      <p className="sio-care-note">👉 Ai nên chú ý: {aiItem.who_should_care}</p>
                    )}
                  </div>
                </div>

                <div className="sio-card-footer">
                  <span className="sio-sample-files">
                    {(svc.changed_files ?? []).slice(0, 2).map(f => (
                      <code key={f}>{f.split('/').pop()}</code>
                    ))}
                    {(svc.changed_files?.length ?? 0) > 2 && (
                      <small>+{(svc.changed_files?.length ?? 0) - 2} file khác</small>
                    )}
                  </span>
                  <button
                    type="button"
                    className="sio-drill-btn"
                    onClick={() =>
                      onInspectServiceFiles(svc.filter_prefix || '', svc.changed_files?.[0])
                    }
                  >
                    Xem chi tiết {svc.changed_file_count} file →
                  </button>
                </div>
              </article>
            )
          })}
        </div>
      </section>

      {/* 4. Cross-Service Impacted Components (Callers & Dependencies) */}
      {(callers.length > 0 || dependencies.length > 0) && (
        <section className="sio-group" aria-label="Service và hạ tầng bị ảnh hưởng chéo">
          <div className="sio-section-head">
            <div>
              <h3>2. Service &amp; Hạ tầng có thể bị ảnh hưởng chéo ({callers.length + dependencies.length})</h3>
              <p>Các thành phần không trực tiếp sửa code nhưng kết nối trực tiếp với service vừa thay đổi trên sơ đồ kiến trúc.</p>
            </div>
          </div>

          <div className="sio-cross-grid">
            {[...callers, ...dependencies].map(item => {
              const aiItem = aiByService.get(item.label.toLowerCase())
              const isFocused = focusedServiceId === item.id
              return (
                <article
                  key={item.id}
                  id={`sio-card-${item.id}`}
                  className={`sio-cross-card is-${item.role}${isFocused ? ' is-focused' : ''}`}
                >
                  <div className="sio-card-head">
                    <div className="sio-card-title">
                      <span className={`sio-status-dot is-${item.role}`} />
                      <h4>{item.label}</h4>
                      <span className="sio-cat-pill">{categoryLabel(item.category)}</span>
                    </div>
                    <span className={`sio-role-tag is-${item.role}`}>
                      {item.role === 'caller' ? 'Gọi vào service sửa' : 'DB / Hạ tầng liên quan'}
                    </span>
                  </div>

                  {(item.owner_names?.length ?? 0) > 0 && (
                    <div className="sio-card-owners">
                      <span>Phụ trách:</span>
                      {item.owner_names!.map(name => (
                        <strong key={name}>{name}</strong>
                      ))}
                    </div>
                  )}

                  <ul className="sio-impact-bullets">
                    {(item.reasons ?? []).map((r, idx) => (
                      <li key={idx}>{r}</li>
                    ))}
                  </ul>
                  {aiItem && <p className="sio-ai-cross-note">✨ {aiItem.impact_summary}</p>}
                </article>
              )
            })}
          </div>
        </section>
      )}

      {/* 5. Unaffected Services (Collapsible Reassurance) */}
      {unaffected.length > 0 && (
        <details className="sio-unaffected">
          <summary>
            ✓ {unaffected.length} service khác không bị ảnh hưởng bởi commit này (thành viên phụ trách có thể bỏ qua)
          </summary>
          <div className="sio-unaffected-list">
            {unaffected.map(svc => (
              <span key={svc.id} className="sio-unaffected-chip">
                <strong>{svc.label}</strong>
                <small>{categoryLabel(svc.category)}</small>
                {(svc.owner_names?.length ?? 0) > 0 && (
                  <em>· {svc.owner_names!.join(', ')}</em>
                )}
              </span>
            ))}
          </div>
        </details>
      )}
    </div>
  )
}
