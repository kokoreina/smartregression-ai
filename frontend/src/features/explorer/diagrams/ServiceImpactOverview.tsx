import { memo, useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  Background,
  Handle,
  MarkerType,
  Position,
  ReactFlow,
  type Edge,
  type Node,
  type NodeProps,
} from '@xyflow/react'
import type { components } from '../../../types/generated'
import { productRequest } from '../../auth/authClient'
import { FormNotice } from '../../auth/AuthViews'
import './serviceImpactOverview.css'

export type CommitServiceImpactOverview = components['schemas']['CommitServiceImpactOverview']
export type ServiceDeepAiExplanation = components['schemas']['ServiceDeepAiExplanation']

type BlastNodeData = {
  label: string
  categoryText: string
  statusText: string
  status: 'changed' | 'caller' | 'dependency'
}

type BlastFlowNode = Node<BlastNodeData, 'serviceBlast'>

const FIT_VIEW_OPTIONS = { padding: 0.22 }
const PRO_OPTIONS = { hideAttribution: true }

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

const boundaryScopeLabel: Record<'boundary' | 'internal_logic' | 'contained', string> = {
  boundary: 'Chạm bề mặt API / DB',
  internal_logic: 'Logic nội bộ',
  contained: 'Gói gọn nội bộ',
}

const confidenceLabel: Record<'high' | 'medium' | 'low', string> = {
  high: '● Xác nhận mạnh',
  medium: '○ Tiềm ẩn cấp Service',
  low: '○ Tham khảo',
}

const ServiceBlastNode = memo(function ServiceBlastNode({ data }: NodeProps<BlastFlowNode>) {
  return (
    <div className="sio-flow-card">
      <Handle type="target" position={Position.Left} className="sio-flow-handle" isConnectable={false} />
      <div className="sio-flow-card-head">
        <span className={`sio-status-dot is-${data.status}`} />
        <strong title={data.label}>{data.label}</strong>
      </div>
      <div className="sio-flow-card-sub">
        <span>{data.categoryText}</span>
        <span>·</span>
        <span>{data.statusText}</span>
      </div>
      <Handle type="source" position={Position.Right} className="sio-flow-handle" isConnectable={false} />
    </div>
  )
})

const NODE_TYPES = { serviceBlast: ServiceBlastNode }

function ServiceDeepAiBlock({
  serviceLabel,
  explanation,
  busy,
  error,
  archived,
  onRequest,
  onRegenerate,
}: {
  serviceLabel: string
  explanation: ServiceDeepAiExplanation | null
  busy: boolean
  error: string
  archived: boolean
  onRequest: () => void
  onRegenerate: () => void
}) {
  const [collapsed, setCollapsed] = useState(false)

  if (explanation) {
    return (
      <div
        className={`sio-deep-ai-box${collapsed ? ' is-collapsed' : ''}`}
        aria-label={`Giải thích sâu từ AI cho ${serviceLabel}`}
      >
        <div className="sio-deep-ai-head">
          <div className="sio-deep-ai-title">
            <span className={`sio-risk-pill is-${explanation.overall_risk}`}>
              {riskLabel[explanation.overall_risk]}
            </span>
            <strong>{explanation.headline}</strong>
          </div>
          <div className="sio-deep-ai-meta-row">
            <span className="sio-ai-meta">
              ✨ {explanation.provider} · {explanation.model} · Lưu dùng chung
            </span>
            <div className="sio-deep-ai-actions">
              <button
                type="button"
                className="sio-deep-ai-action-btn"
                onClick={() => setCollapsed(prev => !prev)}
                aria-expanded={!collapsed}
              >
                {collapsed ? 'Mở rộng' : 'Thu gọn'}
              </button>
              <button
                type="button"
                className="sio-deep-ai-action-btn"
                disabled={busy || archived}
                onClick={onRegenerate}
                title="Gọi AI tạo lại phân tích mới nhất cho service này"
              >
                {busy ? (
                  <>
                    <span className="sio-btn-spinner" aria-hidden="true" />
                    Đang tạo lại…
                  </>
                ) : (
                  '↻ Tạo lại'
                )}
              </button>
            </div>
          </div>
        </div>

        {error && <FormNotice error>{error}</FormNotice>}

        {!collapsed && (
          <>
            <div className="sio-deep-ai-grid">
              <div>
                <span className="sio-deep-ai-label">Thay đổi cụ thể (AI phân tích)</span>
                <p>{explanation.what_changed}</p>
              </div>
              <div>
                <span className="sio-deep-ai-label">Tác động &amp; lan truyền chi tiết</span>
                <p>{explanation.impact_detail}</p>
              </div>
            </div>

            {(explanation.recommended_checks?.length ?? 0) > 0 && (
              <div className="sio-ai-checks">
                <strong>Kịch bản / luồng nên ưu tiên kiểm tra cho {serviceLabel}:</strong>
                <ul>
                  {explanation.recommended_checks!.map((chk, idx) => (
                    <li key={idx}>{chk}</li>
                  ))}
                </ul>
              </div>
            )}

            {explanation.who_should_care && (
              <p className="sio-care-note">👉 Ai nên chú ý: {explanation.who_should_care}</p>
            )}
          </>
        )}
      </div>
    )
  }

  return (
    <div className="sio-deep-ai-cta-row">
      <button
        type="button"
        className="sio-deep-ai-btn"
        disabled={busy || archived}
        onClick={onRequest}
      >
        {busy ? (
          <>
            <span className="sio-btn-spinner" aria-hidden="true" />
            Đang nhờ AI phân tích sâu {serviceLabel}…
          </>
        ) : (
          '✨ Nhờ AI giải thích sâu về Service này'
        )}
      </button>
      {error && <FormNotice error>{error}</FormNotice>}
    </div>
  )
}

export function ServiceImpactOverview({
  project,
  overview,
  loading,
  archived,
  onServiceAiSaved,
  onInspectServiceFiles,
}: {
  project: string
  overview: CommitServiceImpactOverview | null
  loading: boolean
  archived: boolean
  onServiceAiSaved: (saved: ServiceDeepAiExplanation) => void
  onInspectServiceFiles: (filterPrefix: string, firstFile?: string) => void
}) {
  const [busyByService, setBusyByService] = useState<Record<string, boolean>>({})
  const [errorByService, setErrorByService] = useState<Record<string, string>>({})
  const [focusedServiceId, setFocusedServiceId] = useState<string | null>(null)
  const wrapRef = useRef<HTMLDivElement | null>(null)
  const hoverRafRef = useRef<number | null>(null)

  const deepAiMap = overview?.service_ai_explanations ?? {}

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

  // Build static graph layout & adjacency map ONCE per overview (zero React re-renders on hover!)
  const { flowNodes, flowEdges, canvasHeight, adjacency } = useMemo(() => {
    const rawNodes = overview?.graph_nodes ?? []
    const rawEdges = overview?.graph_edges ?? []
    const adj = new Map<string, { nodes: Set<string>; edges: Set<string> }>()
    if (!rawNodes.length) {
      return {
        flowNodes: [] as BlastFlowNode[],
        flowEdges: [] as Edge[],
        canvasHeight: 220,
        adjacency: adj,
      }
    }

    for (const n of rawNodes) {
      adj.set(n.id, { nodes: new Set([n.id]), edges: new Set() })
    }
    for (const e of rawEdges) {
      adj.get(e.source)?.nodes.add(e.target)
      adj.get(e.source)?.edges.add(e.id)
      adj.get(e.target)?.nodes.add(e.source)
      adj.get(e.target)?.edges.add(e.id)
    }

    const colCaller = rawNodes.filter(n => n.status === 'caller')
    const colChanged = rawNodes.filter(n => n.status === 'changed')
    const colDep = rawNodes.filter(n => n.status === 'dependency')

    const columns: Array<{ key: string; items: typeof rawNodes }> = []
    if (colCaller.length) columns.push({ key: 'caller', items: colCaller })
    if (colChanged.length) columns.push({ key: 'changed', items: colChanged })
    if (colDep.length) columns.push({ key: 'dependency', items: colDep })

    const xGap = 370
    const yGap = 118
    const maxColLen = Math.max(...columns.map(c => c.items.length), 1)
    const totalH = Math.max(240, maxColLen * yGap + 64)

    const nodes: BlastFlowNode[] = []
    columns.forEach((col, colIdx) => {
      const colHeight = (col.items.length - 1) * yGap + 78
      const startY = Math.max(24, (totalH - colHeight) / 2)
      col.items.forEach((item, rowIdx) => {
        const statusText =
          item.status === 'changed'
            ? `Sửa ${item.changed_file_count ?? 0} file`
            : item.status === 'caller'
              ? 'Gọi vào service sửa'
              : 'DB / Hạ tầng liên quan'
        nodes.push({
          id: item.id,
          type: 'serviceBlast',
          position: { x: 24 + colIdx * xGap, y: startY + rowIdx * yGap },
          draggable: false,
          selectable: true,
          className: `sio-flow-node is-${item.status}`,
          data: {
            label: item.label,
            categoryText: categoryLabel(item.category),
            statusText,
            status: item.status,
          },
        })
      })
    })

    const edges: Edge[] = rawEdges.map(edge => {
      const isHigh = (edge.confidence ?? 'medium') === 'high'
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
        animated: false,
        className: `sio-flow-edge is-${edge.relation}${isHigh ? ' is-high-conf' : ''}`,
        label: edge.protocol || undefined,
        style: {
          stroke,
          strokeWidth: isHigh ? 2.2 : 1.6,
          strokeDasharray: isHigh ? undefined : '6 4',
        },
        labelStyle: {
          fill: '#e2e8f0',
          fontSize: 10.5,
          fontWeight: 600,
        },
        labelBgStyle: {
          fill: '#0f172a',
          fillOpacity: 0.9,
        },
        labelBgPadding: [6, 3] as [number, number],
        labelBgBorderRadius: 4,
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color: stroke,
          width: 15,
          height: 15,
        },
      }
    })

    return {
      flowNodes: nodes,
      flowEdges: edges,
      canvasHeight: Math.min(540, totalH + 30),
      adjacency: adj,
    }
  }, [overview])

  const applyHoverHighlight = useCallback(
    (nodeId: string | null) => {
      if (hoverRafRef.current !== null) {
        window.cancelAnimationFrame(hoverRafRef.current)
      }
      hoverRafRef.current = window.requestAnimationFrame(() => {
        hoverRafRef.current = null
        const wrap = wrapRef.current
        if (!wrap) return
        if (!nodeId) {
          wrap.classList.remove('sio-is-hovering')
          wrap.querySelectorAll('.sio-hi').forEach(el => el.classList.remove('sio-hi'))
          return
        }
        const adj = adjacency.get(nodeId)
        if (!adj) return
        wrap.classList.add('sio-is-hovering')
        wrap.querySelectorAll<HTMLElement>('.react-flow__node').forEach(el => {
          const id = el.getAttribute('data-id') ?? ''
          el.classList.toggle('sio-hi', adj.nodes.has(id))
        })
        wrap.querySelectorAll<Element>('.react-flow__edge').forEach(el => {
          const id =
            el.getAttribute('data-id') ??
            (el.getAttribute('data-testid') ?? '').replace(/^rf__edge-/, '')
          el.classList.toggle('sio-hi', adj.edges.has(id))
        })
      })
    },
    [adjacency],
  )

  useEffect(() => {
    return () => {
      if (hoverRafRef.current !== null) {
        window.cancelAnimationFrame(hoverRafRef.current)
      }
    }
  }, [])

  const handleNodeMouseEnter = useCallback(
    (_evt: React.MouseEvent, node: BlastFlowNode) => {
      applyHoverHighlight(node.id)
    },
    [applyHoverHighlight],
  )

  const handleNodeMouseLeave = useCallback(() => {
    applyHoverHighlight(null)
  }, [applyHoverHighlight])

  const handleNodeClick = useCallback((_evt: React.MouseEvent, node: BlastFlowNode) => {
    setFocusedServiceId(node.id)
    const target = document.getElementById(`sio-card-${node.id}`)
    if (target) {
      target.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
    }
  }, [])

  async function requestServiceDeepAi(serviceId: string, force = false) {
    if (!overview || busyByService[serviceId] || archived) return
    setBusyByService(prev => ({ ...prev, [serviceId]: true }))
    setErrorByService(prev => ({ ...prev, [serviceId]: '' }))
    try {
      const saved = await productRequest<ServiceDeepAiExplanation>(
        `/projects/${project}/changes/service-overview/service-ai`,
        'POST',
        {
          commit: overview.target_commit,
          ...(overview.base_commit ? { base: overview.base_commit } : {}),
          service_id: serviceId,
          ...(force ? { force: true } : {}),
          idempotency_key: `svc-ai-${crypto.randomUUID().replace(/-/g, '').slice(0, 24)}`,
        },
      )
      onServiceAiSaved(saved)
    } catch (cause) {
      setErrorByService(prev => ({
        ...prev,
        [serviceId]:
          cause instanceof Error
            ? cause.message
            : 'Chưa tạo được giải thích AI sâu cho Service này.',
      }))
    } finally {
      setBusyByService(prev => ({ ...prev, [serviceId]: false }))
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
      {/* 1. Blast Radius KPI Summary */}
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
      </section>

      {/* 2. Blast Radius Mini-Graph (Service-to-Service, 60 FPS CSS hover) */}
      {flowNodes.length > 0 && (
        <section className="sio-graph-card" aria-label="Sơ đồ vùng ảnh hưởng cấp Service">
          <div className="sio-section-head">
            <div>
              <h3>Sơ đồ vùng ảnh hưởng cấp Service</h3>
              <p>
                Chỉ hiển thị các service liên quan tới commit này (rê chuột để làm sáng luồng, bấm vào service để nhảy xuống thẻ giải thích bên dưới).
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

          <div ref={wrapRef} className="sio-flow-wrap" style={{ height: `${canvasHeight}px` }}>
            <ReactFlow
              nodes={flowNodes}
              edges={flowEdges}
              nodeTypes={NODE_TYPES}
              fitView
              fitViewOptions={FIT_VIEW_OPTIONS}
              proOptions={PRO_OPTIONS}
              nodesDraggable={false}
              nodesConnectable={false}
              elementsSelectable
              panOnDrag
              zoomOnScroll={false}
              onNodeMouseEnter={handleNodeMouseEnter}
              onNodeMouseLeave={handleNodeMouseLeave}
              onNodeClick={handleNodeClick}
            >
              <Background color="rgba(148, 163, 184, 0.14)" gap={20} size={1} />
            </ReactFlow>
          </div>
        </section>
      )}

      {/* 3. Changed Services Summary Cards with Per-Service 1-Click AI */}
      <section className="sio-group" aria-label="Danh sách Service có mã nguồn thay đổi">
        <div className="sio-section-head">
          <div>
            <h3>1. Service có mã nguồn thay đổi ({changedServices.length})</h3>
            <p>Tóm tắt nhanh commit đã sửa gì bên trong từng service — bấm «Nhờ AI giải thích sâu» trên từng service khi cần phân tích chi tiết.</p>
          </div>
        </div>

        <div className="sio-cards-grid">
          {changedServices.map(svc => {
            const deepAi = deepAiMap[svc.id] ?? null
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

                <div className="sio-layer-row">
                  <span
                    className={`sio-boundary-pill is-${svc.boundary_scope ?? 'boundary'}`}
                  >
                    {boundaryScopeLabel[svc.boundary_scope ?? 'boundary']}
                  </span>
                  {svc.cosmetic_only && (
                    <span className="sio-semantic-pill is-cosmetic">Chỉ đổi hình thức (No-op)</span>
                  )}
                  {svc.observational_only && (
                    <span className="sio-semantic-pill is-observational">Chỉ log/debug · Tác động thấp</span>
                  )}
                  {(svc.touched_layers ?? []).map(layer => (
                    <span key={layer} className="sio-layer-pill">
                      {layer}
                    </span>
                  ))}
                </div>

                {(svc.impacted_endpoints?.length ?? 0) > 0 && (
                  <div className="sio-endpoint-row">
                    <span className="sio-endpoint-label">Endpoint / Queue chạm tới:</span>
                    {svc.impacted_endpoints!.slice(0, 6).map(ep => (
                      <code key={ep} className="sio-endpoint-chip">
                        {ep}
                      </code>
                    ))}
                  </div>
                )}

                <div className="sio-card-body">
                  <div className="sio-block">
                    <strong>Đã thay đổi gì (phân tích tĩnh):</strong>
                    <p>{svc.what_changed_summary}</p>
                  </div>

                  <div className="sio-block">
                    <strong>Ảnh hưởng ra sao:</strong>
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
                  </div>

                  <ServiceDeepAiBlock
                    serviceLabel={svc.label}
                    explanation={deepAi}
                    busy={Boolean(busyByService[svc.id])}
                    error={errorByService[svc.id] ?? ''}
                    archived={archived}
                    onRequest={() => void requestServiceDeepAi(svc.id, false)}
                    onRegenerate={() => void requestServiceDeepAi(svc.id, true)}
                  />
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

      {/* 4. Cross-Service Impacted Components (Callers & Dependencies) with Per-Service 1-Click AI */}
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
              const deepAi = deepAiMap[item.id] ?? null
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
                    <div className="sio-card-badges">
                      <span className={`sio-conf-pill is-${item.confidence ?? 'medium'}`}>
                        {confidenceLabel[item.confidence ?? 'medium']}
                      </span>
                      <span className={`sio-role-tag is-${item.role}`}>
                        {item.role === 'caller' ? 'Gọi vào service sửa' : 'DB / Hạ tầng liên quan'}
                      </span>
                    </div>
                  </div>

                  {(item.owner_names?.length ?? 0) > 0 && (
                    <div className="sio-card-owners">
                      <span>Phụ trách:</span>
                      {item.owner_names!.map(name => (
                        <strong key={name}>{name}</strong>
                      ))}
                    </div>
                  )}

                  {(item.matched_endpoints?.length ?? 0) > 0 && (
                    <div className="sio-endpoint-row">
                      <span className="sio-endpoint-label">Khớp Endpoint / Queue:</span>
                      {item.matched_endpoints!.map(ep => (
                        <code key={ep} className="sio-endpoint-chip is-matched">
                          {ep}
                        </code>
                      ))}
                    </div>
                  )}

                  <ul className="sio-impact-bullets">
                    {(item.reasons ?? []).map((r, idx) => (
                      <li key={idx}>{r}</li>
                    ))}
                  </ul>

                  {(item.evidence_chain?.length ?? 0) > 0 && (
                    <div className="sio-evidence-box">
                      <span className="sio-evidence-title">Chuỗi bằng chứng truy vết</span>
                      <ul>
                        {item.evidence_chain!.map((line, idx) => (
                          <li key={idx}>{line}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  <ServiceDeepAiBlock
                    serviceLabel={item.label}
                    explanation={deepAi}
                    busy={Boolean(busyByService[item.id])}
                    error={errorByService[item.id] ?? ''}
                    archived={archived}
                    onRequest={() => void requestServiceDeepAi(item.id, false)}
                    onRegenerate={() => void requestServiceDeepAi(item.id, true)}
                  />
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
