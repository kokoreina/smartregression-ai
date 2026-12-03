import { memo, useMemo } from 'react'
import { ReactFlow, Background, Controls, Handle, Position, BaseEdge, EdgeLabelRenderer, MarkerType, type Edge, type EdgeProps, type Node, type NodeProps, type ReactFlowInstance } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { branchColor, shortLabel, type Camera, type Diagram, type DiagramNode } from './types'

type Card = Node<{ value: DiagramNode; expand: (path: string) => void; opened: boolean; hue: string; downTree: boolean; rightTree: boolean }, 'diagramCard'>
type Link = Edge<{ points: number[][]; active: boolean; labelAt: [number, number] | null }, 'diagramLink'>
export type DiagramFlow = ReactFlowInstance<Card, Link>

const DiagramCard = memo(function DiagramCard({ data, selected }: NodeProps<Card>) {
  const { value, hue, downTree, rightTree } = data
  const folder = value.kind === 'directory' || value.kind === 'repository' || value.kind === 'module'
  return <div className={`sr-diagram-card kind-${value.kind}${rightTree ? ' is-right-tree' : ''}${selected ? ' is-selected' : ''}`} style={{ '--branch-color': hue } as React.CSSProperties}>
    <Handle type="target" position={downTree ? Position.Top : Position.Left} className="sr-diagram-handle" />
    <span className="sr-card-kind"><span aria-hidden="true">{folder ? '▧' : '◇'}</span> {value.kind === 'component' ? 'VAI TRÒ' : value.kind === 'repository' ? 'DỰ ÁN' : value.kind === 'directory' ? 'THƯ MỤC' : value.kind === 'module' ? 'NHÓM' : 'FILE'}</span>
    <strong title={value.path || value.label}>{shortLabel(value.label)}</strong>
    <span className="sr-card-meta">{value.kind === 'symlink' ? '↗ Liên kết · không đọc đích' : value.kind === 'submodule' ? '⊞ Repo con · không đọc đích' : value.kind === 'component' ? 'Xem vai trò và bằng chứng' : folder ? `${value.member_count} file bên trong` : 'Xem bằng chứng và ảnh hưởng'}</span>
    {folder && value.kind !== 'repository' && <button type="button" className="nodrag nopan sr-branch-toggle" aria-label={`${data.opened ? 'Thu gọn' : 'Mở'} ${value.path}`} aria-expanded={data.opened} onClick={event => { event.stopPropagation(); data.expand(value.path) }}>{data.opened ? '−' : '+'}</button>}
    <Handle type="source" position={downTree ? Position.Bottom : Position.Right} className="sr-diagram-handle" />
  </div>
})

function DiagramLink(props: EdgeProps<Link>) {
  const points = props.data?.points.length ? props.data.points : [[props.sourceX, props.sourceY], [props.targetX, props.targetY]]
  const path = points.map((point, i) => `${i ? 'L' : 'M'}${point[0]},${point[1]}`).join(' ')
  const middle = points[Math.floor((points.length - 1) / 2)]!
  const next = points[Math.min(Math.floor((points.length - 1) / 2) + 1, points.length - 1)]!
  const labelAt = props.data?.labelAt ?? [(middle[0]! + next[0]!) / 2, (middle[1]! + next[1]!) / 2]
  return <><BaseEdge id={props.id} path={path} markerEnd={props.markerEnd} style={props.style} interactionWidth={18} />
    {props.label && <EdgeLabelRenderer><span className={`sr-edge-label${props.data?.active ? ' is-active' : ''}`} style={{ transform: `translate(-50%, -50%) translate(${labelAt[0]}px,${labelAt[1]}px)` }}>{props.label}</span></EdgeLabelRenderer>}</>
}

const nodeTypes = { diagramCard: DiagramCard }
const edgeTypes = { diagramLink: DiagramLink }

export function DiagramCanvas({ value, selected, selectedNode, expanded, activeStep, onChoose, onExpand, onInit, onMove, camera, impactDistance }: {
  value: Diagram; selected: string; expanded: string[]; activeStep: number | null;
  onChoose: (path: string, edgeId?: string) => void; onExpand: (path: string) => void;
  onInit: (flow: ReactFlowInstance<Card, Link>) => void; onMove: (camera: Camera) => void; camera: Camera | null;
  selectedNode?: string;
  impactDistance?: Record<string, number>;
}) {
  const step = activeStep === null ? null : value.steps[activeStep]
  const downTree = value.mode === 'structure' && value.view_query?.orientation !== 'right'
  const rightTree = value.mode === 'structure' && value.view_query?.orientation === 'right'
  const nodes = useMemo<Card[]>(() => value.nodes.map(node => ({ id: node.id, type: 'diagramCard',
    position: { x: node.x, y: node.y }, width: node.width, height: node.height,
    data: { value: node, expand: onExpand, opened: expanded.includes(node.path), hue: branchColor(node.path), downTree, rightTree },
    selected: (selectedNode ? node.id === selectedNode : node.path === selected) || !!step?.node_ids.includes(node.id),
    ariaLabel: node.kind === 'component' ? `${node.label}. ${node.role ?? ''}` : `${node.label}, ${node.path}, ${node.member_count} file`,
    style: { width: node.width, height: node.height, opacity: step && !step.node_ids.includes(node.id) ? .3 : 1 },
  })), [value, selected, selectedNode, step, onExpand, expanded, downTree, rightTree])
  const edges = useMemo<Link[]>(() => value.edges.map(edge => ({ id: edge.id, type: 'diagramLink', source: edge.source, target: edge.target,
    data: { points: edge.points, active: !!step?.edge_ids.includes(edge.id), labelAt: edge.label_at },
    label: value.mode === 'structure' ? undefined : edge.label || `${edge.kind === 'imports' ? 'sử dụng' : edge.kind === 'calls' ? 'gọi' : 'liên kết'}${edge.weight > 1 ? ` ×${edge.weight}` : ''}`,
    ariaLabel: `${edge.kind}, ${edge.weight} quan hệ`,
    markerEnd: value.mode === 'structure' ? undefined : { type: MarkerType.ArrowClosed, color: step?.edge_ids.includes(edge.id) ? '#0d9488' : '#94a3b8' },
    style: { stroke: step?.edge_ids.includes(edge.id) ? '#2563eb' : impactDistance ? (impactDistance[value.nodes.find(n => n.id === edge.source)?.path ?? ''] ?? 0) > 1 ? '#7c3aed' : '#2563eb' : value.mode === 'structure' ? '#94a3b8' : '#64748b', strokeDasharray: impactDistance && (impactDistance[value.nodes.find(n => n.id === edge.source)?.path ?? ''] ?? 0) > 1 ? '7 4' : undefined, strokeWidth: step?.edge_ids.includes(edge.id) ? 3 : 1.5, opacity: step && !step.edge_ids.includes(edge.id) ? .18 : 1 },
  })), [value, step, impactDistance])
  return <ReactFlow<Card, Link> nodes={nodes} edges={edges} nodeTypes={nodeTypes} edgeTypes={edgeTypes}
    ariaLabelConfig={{ 'controls.zoomIn.ariaLabel': 'Phóng to', 'controls.zoomOut.ariaLabel': 'Thu nhỏ', 'controls.fitView.ariaLabel': 'Vừa khung' }}
    nodesDraggable={false} nodesConnectable={false} minZoom={.1} maxZoom={3}
    defaultViewport={camera ?? undefined} fitView={!camera} fitViewOptions={{ padding: .18, maxZoom: 1.1 }}
    onInit={onInit} onMoveEnd={(_, viewport) => onMove(viewport)}
    onNodeClick={(_, node) => onChoose(node.data.value.path, `node:${node.id}`)}
    onEdgeClick={(_, edge) => { const proof = value.edges.find(e => e.id === edge.id)?.evidence[0]; if (proof) onChoose(proof.path, edge.id) }}
    proOptions={{ hideAttribution: false }}><Background gap={22} size={1} color="#cbd5e1" /><Controls showInteractive={false} /></ReactFlow>
}
