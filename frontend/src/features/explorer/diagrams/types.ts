import type { components } from '../../../types/generated'

type RawDiagram = components['schemas']['DiagramDocument']
export type Diagram = Omit<Required<RawDiagram>, 'nodes' | 'edges'> & { nodes: DiagramNode[]; edges: DiagramEdge[] }
export type Query = Required<components['schemas']['DiagramQuery']>
export type Mode = Query['mode']
export type DiagramNode = Required<components['schemas']['DiagramNode']>
export type DiagramEdge = Required<components['schemas']['DiagramEdge']>
export type Proof = components['schemas']['GraphEvidence']
export type SavedState = Omit<Required<components['schemas']['DiagramState']>, 'query' | 'camera'> & { query: Query; camera: Camera | null }
export type Camera = Required<components['schemas']['DiagramCamera']>
export const modes: { id: Mode; title: string; description: string }[] = [
  { id: 'structure', title: 'Cấu trúc', description: 'Thư mục và file trong repository' },
  { id: 'architecture', title: 'Kiến trúc', description: 'Tổng quan module và luồng quan hệ' },
  { id: 'dependencies', title: 'Phụ thuộc', description: 'Imports, lời gọi và ảnh hưởng tiềm năng' },
]
export function defaultQuery(mode: Mode): Query {
  return { mode, scope: '', focus: '', expanded: [], search: '', direction: 'both', depth: 2, relation: 'imports', orientation: 'down' }
}
export function readDiagram(value: RawDiagram, commit: string, mode: Mode): Diagram {
  if (value.schema_version !== '1.0.0' || value.commit !== commit || value.mode !== mode || !Array.isArray(value.nodes) || value.nodes.length > 150 || !Array.isArray(value.edges) || value.edges.length > 1000) throw new Error('Sơ đồ không khớp phiên bản đang xem.')
  const ids = new Set(value.nodes.map(n => n.id))
  const edgeIds = new Set(value.edges.map(e => e.id))
  if (ids.size !== value.nodes.length || edgeIds.size !== value.edges.length || value.nodes.some(n => ![n.x, n.y, n.width, n.height].every(Number.isFinite) || (n.width ?? 0) <= 0 || (n.height ?? 0) <= 0) || value.edges.some(e => !ids.has(e.source) || !ids.has(e.target) || e.evidence?.some(p => p.commit !== commit))) throw new Error('Dữ liệu sơ đồ hoặc bằng chứng chưa hợp lệ.')
  return { ...value, schema_version: value.schema_version ?? '1.0.0', scope: value.scope ?? '', view_query: value.view_query ?? null, steps: value.steps ?? [], coverage: value.coverage ?? null, truncated: value.truncated ?? false, layout_engine: value.layout_engine ?? 'pending', layout_version: value.layout_version ?? '', limitations: value.limitations ?? [],
    nodes: value.nodes.map(n => ({ ...n, x: n.x ?? 0, y: n.y ?? 0, width: n.width ?? 200, height: n.height ?? 72, parent: n.parent ?? null, member_count: n.member_count ?? 0, members: n.members ?? [], evidence: n.evidence ?? [], role: n.role ?? null, component_type: n.component_type ?? null })),
    edges: value.edges.map(e => ({ ...e, weight: e.weight ?? 1, evidence: e.evidence ?? [], points: e.points ?? [], label_at: e.label_at ?? null, label: e.label ?? null })),
  }
}
export function branchColor(path: string): string {
  const colors = ['#0d9488', '#7c3aed', '#d97706', '#2563eb', '#be185d', '#4d7c0f']
  return colors[Array.from(path.split('/')[0] ?? '').reduce((sum, c) => sum + c.charCodeAt(0), 0) % colors.length]!
}
export function shortLabel(value: string): string { return value.length <= 32 ? value : value.slice(0, 29) + '…' }
