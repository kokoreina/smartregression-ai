import { memo, useCallback, useMemo, useRef, useState } from 'react'
import {
  Background,
  Handle,
  MarkerType,
  Position,
  ReactFlow,
  type Edge,
  type Node,
  type NodeProps,
  type ReactFlowInstance,
} from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import type { components } from '../../../types/generated'

type CommitImpact = components['schemas']['CommitImpact']
type CommitChange = CommitImpact['changes'][number]
type ImpactDetail = NonNullable<CommitImpact['impacted_files']>[number]

type ImpactNodeRole = 'source' | 'direct' | 'indirect'

interface ImpactCardData extends Record<string, unknown> {
  path: string
  basename: string
  dirHint: string
  tier: ImpactNodeRole
  changeKind?: CommitChange['change']
  roleLabel: string
  strength?: ImpactDetail['impact_strength']
  isTest?: boolean
  metaLine: string
  dimmed: boolean
  highlighted: boolean
}

type ImpactFlowNode = Node<ImpactCardData, 'impactCard'>
type ImpactFlowEdge = Edge

const MAX_DIRECT_DEFAULT = 12
const MAX_INDIRECT_DEFAULT = 16

function basenameOf(path: string): string {
  const parts = path.split('/')
  return parts[parts.length - 1] || path
}

function shortDirOf(path: string): string {
  const parts = path.split('/')
  if (parts.length <= 1) return ''
  const dir = parts.slice(0, -1)
  if (dir.length <= 2) return dir.join('/')
  return `…/${dir.slice(-2).join('/')}`
}

const changeLabel: Record<CommitChange['change'], string> = {
  added: 'Thêm',
  modified: 'Sửa',
  deleted: 'Xóa',
}

const strengthRank: Record<string, number> = { high: 0, medium: 1, low: 2 }

const ImpactCard = memo(function ImpactCard({ data }: NodeProps<ImpactFlowNode>) {
  const tierClass =
    data.tier === 'source'
      ? 'is-source'
      : data.tier === 'direct'
        ? 'is-direct'
        : 'is-indirect'
  const strengthClass = data.strength ? `strength-${data.strength}` : ''
  return (
    <div
      className={`fi-node ${tierClass} ${strengthClass}${data.isTest ? ' is-test' : ''}${data.dimmed ? ' is-dimmed' : ''}${data.highlighted ? ' is-highlighted' : ''}`}
      title={data.path}
    >
      {data.tier !== 'source' && (
        <Handle type="target" position={Position.Left} className="fi-handle" />
      )}
      <div className="fi-node-top">
        {data.tier === 'source' && data.changeKind ? (
          <span className={`fi-badge change-${data.changeKind}`}>{changeLabel[data.changeKind]}</span>
        ) : (
          <span className={`fi-badge tier-${data.tier}`}>
            {data.isTest ? 'Test' : data.tier === 'direct' ? 'Trực tiếp' : 'Gián tiếp'}
          </span>
        )}
        <span className="fi-role">{data.roleLabel}</span>
      </div>
      <strong className="fi-node-name">{data.basename}</strong>
      {data.dirHint && <span className="fi-node-dir">{data.dirHint}</span>}
      <span className="fi-node-meta">{data.metaLine}</span>
      {data.tier !== 'indirect' && (
        <Handle type="source" position={Position.Right} className="fi-handle" />
      )}
    </div>
  )
})

const nodeTypes = { impactCard: ImpactCard }

export function FocusedImpactDiagram({
  value,
  selected,
  onSelectFile,
  onInspectImpact,
}: {
  value: CommitImpact
  selected: string
  onSelectFile: (path: string) => void
  onInspectImpact: (sourcePath: string, targetPath: string) => void
}) {
  const flowRef = useRef<ReactFlowInstance<ImpactFlowNode, ImpactFlowEdge> | null>(null)
  const [pickedSource, setPickedSource] = useState('')
  const [hoveredId, setHoveredId] = useState<string | null>(null)
  const [showAllNodes, setShowAllNodes] = useState(false)

  const detailByPair = useMemo(() => {
    const map = new Map<string, ImpactDetail>()
    for (const item of value.impacted_files ?? []) {
      map.set(`${item.source_path}::${item.path}`, item)
    }
    return map
  }, [value.impacted_files])

  const detailByPath = useMemo(() => {
    const map = new Map<string, ImpactDetail>()
    for (const item of value.impacted_files ?? []) {
      if (!map.has(item.path)) map.set(item.path, item)
    }
    return map
  }, [value.impacted_files])

  const getCounts = useCallback(
    (item: CommitChange) => {
      const directList = item.direct_dependents?.length
        ? item.direct_dependents
        : value.impact.direct.filter(p => value.impact.paths[p]?.[0] === item.path)
      const indirectList = item.indirect_dependents?.length
        ? item.indirect_dependents
        : value.impact.indirect.filter(p => value.impact.paths[p]?.[0] === item.path)
      return { directList, indirectList }
    },
    [value.impact.direct, value.impact.indirect, value.impact.paths],
  )

  const impactedChangedFiles = useMemo(() => {
    return value.changes
      .filter(item => item.semantic_impact !== 'cosmetic')
      .map(item => {
        const { directList, indirectList } = getCounts(item)
        return {
          item,
          directCount: directList.length,
          indirectCount: indirectList.length,
          total: directList.length + indirectList.length,
        }
      })
      .filter(entry => entry.total > 0)
      .sort(
        (a, b) =>
          b.directCount * 3 + b.indirectCount - (a.directCount * 3 + a.indirectCount) ||
          a.item.path.localeCompare(b.item.path),
      )
  }, [value.changes, getCounts])

  const activeEntry = useMemo(() => {
    if (!impactedChangedFiles.length) return null
    if (pickedSource) {
      const hit = impactedChangedFiles.find(e => e.item.path === pickedSource)
      if (hit) return hit
    }
    if (selected) {
      const hit = impactedChangedFiles.find(e => e.item.path === selected)
      if (hit) return hit
    }
    return impactedChangedFiles[0] ?? null
  }, [impactedChangedFiles, pickedSource, selected])

  const graphData = useMemo(() => {
    if (!activeEntry) {
      return { nodes: [] as ImpactFlowNode[], edges: [] as ImpactFlowEdge[], hiddenCount: 0 }
    }
    const sourceChange = activeEntry.item
    const sourcePath = sourceChange.path
    const { directList, indirectList } = getCounts(sourceChange)

    const lookupDetail = (path: string): ImpactDetail | undefined =>
      detailByPair.get(`${sourcePath}::${path}`) ?? detailByPath.get(path)

    const sortedDirect = [...new Set(directList)]
      .filter(p => p !== sourcePath)
      .sort((a, b) => {
        const da = lookupDetail(a)
        const db = lookupDetail(b)
        const ra = strengthRank[da?.impact_strength ?? 'medium'] ?? 1
        const rb = strengthRank[db?.impact_strength ?? 'medium'] ?? 1
        if (ra !== rb) return ra - rb
        const ta = da?.is_test ? 0 : 1
        const tb = db?.is_test ? 0 : 1
        if (ta !== tb) return ta - tb
        return a.localeCompare(b)
      })

    const shownDirect = showAllNodes ? sortedDirect : sortedDirect.slice(0, MAX_DIRECT_DEFAULT)
    const shownDirectSet = new Set(shownDirect)
    const hiddenDirect = sortedDirect.length - shownDirect.length

    // Map each indirect dependent to its Column-2 direct parent via indirect_chains or impact.paths.
    const indirectParentMap = new Map<string, string>()
    const chains = sourceChange.indirect_chains ?? {}
    for (const indPath of indirectList) {
      if (indPath === sourcePath || shownDirectSet.has(indPath)) continue
      const chain = chains[indPath] ?? value.impact.paths[indPath] ?? []
      const directParent =
        chain.find(step => shownDirectSet.has(step)) ??
        (chain.length >= 2 && shownDirectSet.has(chain[1]!) ? chain[1]! : shownDirect[0])
      if (directParent) indirectParentMap.set(indPath, directParent)
    }

    const directIndexMap = new Map(shownDirect.map((p, idx) => [p, idx]))
    const sortedIndirect = [...indirectParentMap.keys()].sort((a, b) => {
      const pa = directIndexMap.get(indirectParentMap.get(a) ?? '') ?? 999
      const pb = directIndexMap.get(indirectParentMap.get(b) ?? '') ?? 999
      if (pa !== pb) return pa - pb
      const ra = strengthRank[lookupDetail(a)?.impact_strength ?? 'low'] ?? 2
      const rb = strengthRank[lookupDetail(b)?.impact_strength ?? 'low'] ?? 2
      if (ra !== rb) return ra - rb
      return a.localeCompare(b)
    })

    const shownIndirect = showAllNodes
      ? sortedIndirect
      : sortedIndirect.slice(0, MAX_INDIRECT_DEFAULT)
    const hiddenIndirect = sortedIndirect.length - shownIndirect.length

    const cardW = 264
    const cardH = 90
    const yStep = 136
    const xCol1 = 40
    const xCol2 = 430
    const xCol3 = 820

    const maxRows = Math.max(1, shownDirect.length, shownIndirect.length)
    const totalHeight = (maxRows - 1) * yStep + cardH
    const sourceY = Math.round((totalHeight - cardH) / 2)

    const directOffsetY = Math.round((totalHeight - ((shownDirect.length - 1) * yStep + cardH)) / 2)
    const indirectOffsetY =
      shownIndirect.length > 0
        ? Math.round((totalHeight - ((shownIndirect.length - 1) * yStep + cardH)) / 2)
        : 0

    const rawEdges: Array<{
      id: string
      source: string
      target: string
      label?: string
      indirect: boolean
    }> = []

    const sourceId = `src:${sourcePath}`
    for (const dPath of shownDirect) {
      const det = lookupDetail(dPath)
      const matchedSym = det?.matched_changed_symbols?.[0] ?? det?.imported_symbols?.[0]
      rawEdges.push({
        id: `e:${sourceId}->dir:${dPath}`,
        source: sourceId,
        target: `dir:${dPath}`,
        label: matchedSym ? matchedSym.slice(0, 22) : 'import',
        indirect: false,
      })
    }
    for (const iPath of shownIndirect) {
      const parentDirect = indirectParentMap.get(iPath)
      if (!parentDirect || !shownDirectSet.has(parentDirect)) continue
      rawEdges.push({
        id: `e:dir:${parentDirect}->ind:${iPath}`,
        source: `dir:${parentDirect}`,
        target: `ind:${iPath}`,
        label: 'gián tiếp',
        indirect: true,
      })
    }

    // Compute hovered branch set (ancestors + descendants of hovered node).
    const activeBranch = new Set<string>()
    if (hoveredId) {
      activeBranch.add(hoveredId)
      let changed = true
      while (changed) {
        changed = false
        for (const e of rawEdges) {
          if (activeBranch.has(e.source) && !activeBranch.has(e.target)) {
            activeBranch.add(e.target)
            changed = true
          }
          if (activeBranch.has(e.target) && !activeBranch.has(e.source)) {
            activeBranch.add(e.source)
            changed = true
          }
        }
      }
    }

    const nodes: ImpactFlowNode[] = []
    const symCount = sourceChange.changed_symbols?.length ?? 0
    const deltaText =
      sourceChange.added_lines != null && sourceChange.removed_lines != null
        ? `+${sourceChange.added_lines} / −${sourceChange.removed_lines} dòng`
        : ''
    const sourceMeta = [
      symCount > 0 ? `${symCount} symbol đổi` : deltaText,
      `${sortedDirect.length} trực tiếp`,
      sortedIndirect.length > 0 ? `${sortedIndirect.length} gián tiếp` : '',
    ]
      .filter(Boolean)
      .join(' · ')

    nodes.push({
      id: sourceId,
      type: 'impactCard',
      position: { x: xCol1, y: Math.max(20, sourceY) },
      width: cardW,
      height: cardH,
      data: {
        path: sourcePath,
        basename: basenameOf(sourcePath),
        dirHint: shortDirOf(sourcePath),
        tier: 'source',
        changeKind: sourceChange.change,
        roleLabel: 'File thay đổi',
        metaLine: sourceMeta || 'File gốc trong commit',
        dimmed: Boolean(hoveredId && !activeBranch.has(sourceId)),
        highlighted: hoveredId === sourceId,
      },
    })

    shownDirect.forEach((dPath, idx) => {
      const id = `dir:${dPath}`
      const det = lookupDetail(dPath)
      const matched = det?.matched_changed_symbols ?? []
      const metaLine = matched.length
        ? `Chạm: ${matched.slice(0, 2).join(', ')}`
        : det?.impact_strength === 'high'
          ? 'Ưu tiên cao · bấm xem code'
          : det?.is_test
            ? 'Nên chạy lại kiểm thử'
            : 'Import trực tiếp · bấm xem'
      nodes.push({
        id,
        type: 'impactCard',
        position: { x: xCol2, y: Math.max(20, directOffsetY + idx * yStep) },
        width: cardW,
        height: cardH,
        data: {
          path: dPath,
          basename: basenameOf(dPath),
          dirHint: shortDirOf(dPath),
          tier: 'direct',
          roleLabel: det?.role_label ?? 'Mã nguồn',
          strength: det?.impact_strength,
          isTest: det?.is_test,
          metaLine,
          dimmed: Boolean(hoveredId && !activeBranch.has(id)),
          highlighted: hoveredId === id,
        },
      })
    })

    shownIndirect.forEach((iPath, idx) => {
      const id = `ind:${iPath}`
      const det = lookupDetail(iPath)
      const parentPath = indirectParentMap.get(iPath)
      nodes.push({
        id,
        type: 'impactCard',
        position: { x: xCol3, y: Math.max(20, indirectOffsetY + idx * yStep) },
        width: cardW,
        height: cardH,
        data: {
          path: iPath,
          basename: basenameOf(iPath),
          dirHint: shortDirOf(iPath),
          tier: 'indirect',
          roleLabel: det?.role_label ?? 'Lan truyền',
          strength: det?.impact_strength,
          isTest: det?.is_test,
          metaLine: parentPath ? `Qua ${basenameOf(parentPath)}` : 'Ảnh hưởng gián tiếp',
          dimmed: Boolean(hoveredId && !activeBranch.has(id)),
          highlighted: hoveredId === id,
        },
      })
    })

    const edges: ImpactFlowEdge[] = rawEdges.map(e => {
      const inBranch = !hoveredId || (activeBranch.has(e.source) && activeBranch.has(e.target))
      const color = e.indirect ? '#a78bfa' : '#10b981'
      return {
        id: e.id,
        source: e.source,
        target: e.target,
        type: 'smoothstep',
        animated: Boolean(hoveredId && inBranch),
        label: e.label,
        labelStyle: {
          fill: '#e2e8f0',
          fontSize: 11,
          fontWeight: 600,
        },
        labelBgStyle: {
          fill: '#0b1220',
          fillOpacity: 0.96,
          stroke: 'rgba(148, 163, 184, 0.35)',
          strokeWidth: 1,
        },
        labelBgPadding: [7, 3] as [number, number],
        labelBgBorderRadius: 6,
        markerEnd: { type: MarkerType.ArrowClosed, color, width: 16, height: 16 },
        style: {
          stroke: color,
          strokeWidth: hoveredId && inBranch ? 2.4 : 1.7,
          strokeDasharray: e.indirect ? '6 4' : undefined,
          opacity: inBranch ? 0.95 : 0.14,
        },
      }
    })

    return { nodes, edges, hiddenCount: hiddenDirect + hiddenIndirect }
  }, [activeEntry, detailByPair, detailByPath, getCounts, hoveredId, showAllNodes, value.impact.paths])

  const canvasHeight = useMemo(() => {
    const directRows = graphData.nodes.filter(n => n.data.tier === 'direct').length
    const indirectRows = graphData.nodes.filter(n => n.data.tier === 'indirect').length
    const rows = Math.max(3, directRows, indirectRows)
    return Math.min(780, Math.max(420, rows * 136 + 88))
  }, [graphData.nodes])

  return (
    <section className="repo-impact-diagram" aria-label="Sơ đồ những phần liên quan">
      <div className="fi-header">
        <div>
          <h3>Sơ đồ những phần liên quan</h3>
          <p>
            Chọn 1 trong các file thay đổi có ảnh hưởng bên dưới để xem nhánh lan truyền gọn gàng
            (nét liền: trực tiếp · nét đứt: gián tiếp). Bấm vào bất kỳ ô ảnh hưởng nào để mở chi tiết mã nguồn.
          </p>
        </div>
        {activeEntry && (
          <div className="fi-header-actions">
            {graphData.hiddenCount > 0 && !showAllNodes && (
              <button
                type="button"
                className="fi-action-btn"
                onClick={() => setShowAllNodes(true)}
              >
                Hiện thêm {graphData.hiddenCount} file
              </button>
            )}
            {showAllNodes && (
              <button
                type="button"
                className="fi-action-btn"
                onClick={() => setShowAllNodes(false)}
              >
                Thu gọn nhánh
              </button>
            )}
            <button
              type="button"
              className="fi-action-btn"
              onClick={() => void flowRef.current?.fitView({ padding: 0.16, duration: 240 })}
            >
              Vừa khung
            </button>
          </div>
        )}
      </div>

      {impactedChangedFiles.length === 0 ? (
        <p className="field-hint">
          Commit này có {value.changes.length} file thay đổi nhưng chưa ghi nhận file nào bị ảnh hưởng
          trong phạm vi đồ thị AST (Python `.py` và JavaScript/TypeScript `.js`, `.jsx`, `.ts`, `.tsx`).
        </p>
      ) : (
        <>
          <div className="fi-file-strip" role="tablist" aria-label="Các file thay đổi có ảnh hưởng">
            <span className="fi-strip-label">
              File có ảnh hưởng ({impactedChangedFiles.length}/{value.changes.length}):
            </span>
            <div className="fi-strip-list">
              {impactedChangedFiles.map(({ item, directCount, indirectCount }) => {
                const isActive = activeEntry?.item.path === item.path
                return (
                  <button
                    key={item.path}
                    type="button"
                    role="tab"
                    aria-selected={isActive}
                    className={`fi-file-chip${isActive ? ' is-active' : ''}`}
                    title={item.path}
                    onClick={() => {
                      setPickedSource(item.path)
                      setHoveredId(null)
                      setShowAllNodes(false)
                      onSelectFile(item.path)
                    }}
                  >
                    <span className={`fi-badge change-${item.change}`}>{changeLabel[item.change]}</span>
                    <span className="fi-chip-text">
                      <strong>{basenameOf(item.path)}</strong>
                      <small>
                        {directCount} trực tiếp
                        {indirectCount > 0 ? ` · ${indirectCount} gián tiếp` : ''}
                      </small>
                    </span>
                  </button>
                )
              })}
            </div>
          </div>

          <div className="fi-canvas-wrap" style={{ height: `${canvasHeight}px` }}>
            <ReactFlow<ImpactFlowNode, ImpactFlowEdge>
              key={`${activeEntry?.item.path ?? ''}:${showAllNodes ? 'all' : 'top'}`}
              nodes={graphData.nodes}
              edges={graphData.edges}
              nodeTypes={nodeTypes}
              nodesDraggable={false}
              nodesConnectable={false}
              elementsSelectable={true}
              minZoom={0.35}
              maxZoom={1.6}
              fitView
              fitViewOptions={{ padding: 0.16, maxZoom: 1.05 }}
              onInit={instance => {
                flowRef.current = instance
              }}
              onNodeMouseEnter={(_, node) => setHoveredId(node.id)}
              onNodeMouseLeave={() => setHoveredId(null)}
              onNodeClick={(_, node) => {
                if (!activeEntry) return
                if (node.data.tier === 'source') {
                  onSelectFile(node.data.path)
                } else {
                  onInspectImpact(activeEntry.item.path, node.data.path)
                }
              }}
              proOptions={{ hideAttribution: true }}
            >
              <Background gap={22} size={1} color="var(--border-strong)" />
            </ReactFlow>
          </div>
        </>
      )}
    </section>
  )
}
