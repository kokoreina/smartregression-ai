import { branchColor, shortLabel, type Diagram } from './types'

// All untrusted labels go through textContent. No HTML, scripts or source excerpts.
export function diagramSvg(value: Diagram): string {
  const ns = 'http://www.w3.org/2000/svg'
  const svg = document.createElementNS(ns, 'svg')
  const width = Math.max(640, ...value.nodes.map(n => n.x + n.width + 48))
  const height = Math.max(300, ...value.nodes.map(n => n.y + n.height + 48)) + 96
  svg.setAttribute('xmlns', ns); svg.setAttribute('viewBox', `0 0 ${width} ${height}`)
  svg.setAttribute('width', String(width)); svg.setAttribute('height', String(height))
  const element = (name: string, attrs: Record<string, string>, text?: string, parent: Element = svg) => {
    const el = document.createElementNS(ns, name)
    Object.entries(attrs).forEach(([key, val]) => el.setAttribute(key, val))
    if (text !== undefined) el.textContent = text
    parent.append(el); return el
  }
  element('title', {}, value.title)
  element('desc', {}, `${value.repository_url} @ ${value.commit}. Filters: ${JSON.stringify(value.view_query)}. ${value.limitations.join(' ')}`)
  element('rect', { width: '100%', height: '100%', fill: '#ffffff' })
  element('text', { x: '24', y: '28', fill: '#0f172a', 'font-size': '19', 'font-family': 'sans-serif' }, value.title)
  element('text', { x: '24', y: '49', fill: '#475569', 'font-size': '11', 'font-family': 'sans-serif' }, `${value.repository_url} · ${value.commit}`)
  element('text', { x: '24', y: '67', fill: '#475569', 'font-size': '11', 'font-family': 'sans-serif' }, `${value.flow_kind} · ${value.layout_engine} · Export: ${new Date().toISOString()}`)
  const group = element('g', { transform: 'translate(0 96)' })
  const byId = new Map(value.nodes.map(n => [n.id, n]))
  for (const edge of value.edges) {
    const a = byId.get(edge.source)!, b = byId.get(edge.target)!
    const points = edge.points.length ? edge.points : [[a.x + a.width, a.y + a.height / 2], [b.x, b.y + b.height / 2]]
    element('polyline', { points: points.map(p => p.join(',')).join(' '), fill: 'none', stroke: '#64748b', 'stroke-width': '1.6' }, undefined, group)
    if (value.mode !== 'structure') {
      const a = points[Math.floor((points.length - 1) / 2)]!, b = points[Math.min(Math.floor((points.length - 1) / 2) + 1, points.length - 1)]!
      const x = edge.label_at?.[0] ?? (a[0]! + b[0]!) / 2, y = edge.label_at?.[1] ?? (a[1]! + b[1]!) / 2
      const label = edge.label || `${edge.kind === 'imports' ? 'sử dụng' : edge.kind === 'calls' ? 'gọi' : 'liên kết'}${edge.weight > 1 ? ` ×${edge.weight}` : ''}`
      const labelWidth = Math.max(80, label.length * 7 + 12)
      element('rect', { x: String(x - labelWidth / 2), y: String(y - 10), width: String(labelWidth), height: '20', fill: '#fff', rx: '4' }, undefined, group)
      element('text', { x: String(x), y: String(y + 4), 'text-anchor': 'middle', fill: '#475569', 'font-size': '11', 'font-family': 'monospace' }, label, group)
    }
    if (value.mode !== 'structure' && points.length > 1) {
      const end = points.at(-1)!, previous = points.at(-2)!
      const angle = Math.atan2(end[1]! - previous[1]!, end[0]! - previous[0]!)
      const tip = [end, [end[0]! - 9 * Math.cos(angle - .45), end[1]! - 9 * Math.sin(angle - .45)], [end[0]! - 9 * Math.cos(angle + .45), end[1]! - 9 * Math.sin(angle + .45)]]
      element('polygon', { points: tip.map(p => p.join(',')).join(' '), fill: '#64748b' }, undefined, group)
    }
  }
  for (const node of value.nodes) {
    const color = branchColor(node.path)
    element('rect', { x: String(node.x), y: String(node.y), width: String(node.width), height: String(node.height), rx: '12', fill: node.kind === 'repository' ? '#0f172a' : '#f8fafc', stroke: color, 'stroke-width': '1.5' }, undefined, group)
    element('text', { x: String(node.x + 12), y: String(node.y + 27), fill: node.kind === 'repository' ? '#fff' : '#0f172a', 'font-size': '12', 'font-family': 'monospace' }, shortLabel(node.label), group)
    element('text', { x: String(node.x + 12), y: String(node.y + 48), fill: node.kind === 'repository' ? '#cbd5e1' : '#475569', 'font-size': '10', 'font-family': 'sans-serif' }, node.kind === 'component' ? shortLabel(node.role ?? 'Vai trò trong dự án') : `${node.kind} · ${node.member_count} file`, group)
  }
  return new XMLSerializer().serializeToString(svg)
}

function save(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob), anchor = document.createElement('a')
  anchor.href = url; anchor.download = filename; anchor.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 2000)
}

export async function exportDiagram(value: Diagram, format: 'svg' | 'png' | 'json'): Promise<void> {
  const filename = `smartregression-${value.mode}-${value.commit.slice(0, 10)}`
  if (format === 'json') { save(new Blob([JSON.stringify({ exported_at: new Date().toISOString(), diagram: value }, null, 2)], { type: 'application/json' }), filename + '.json'); return }
  const svg = diagramSvg(value)
  if (format === 'svg') { save(new Blob([svg], { type: 'image/svg+xml;charset=utf-8' }), filename + '.svg'); return }
  const url = URL.createObjectURL(new Blob([svg], { type: 'image/svg+xml' }))
  try {
    const img = new Image()
    await new Promise<void>((resolve, reject) => { img.onload = () => resolve(); img.onerror = () => reject(new Error('Không tạo được ảnh sơ đồ. Hãy tải SVG.')); img.src = url })
    const canvas = document.createElement('canvas')
    const scale = Math.min(2, 8192 / Math.max(img.width, img.height))
    canvas.width = Math.ceil(img.width * scale); canvas.height = Math.ceil(img.height * scale)
    const context = canvas.getContext('2d')
    if (!context) throw new Error('Trình duyệt chưa hỗ trợ xuất ảnh.')
    context.drawImage(img, 0, 0, canvas.width, canvas.height)
    const blob = await new Promise<Blob | null>(resolve => canvas.toBlob(resolve, 'image/png'))
    if (!blob) throw new Error('Ảnh vượt giới hạn bộ nhớ; hãy tải SVG.')
    save(blob, filename + '.png')
  } finally { URL.revokeObjectURL(url) }
}
