import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import type { components } from '../../../types/generated'
import { productRequest } from '../../auth/authClient'
import { FormNotice } from '../../auth/AuthViews'

export type ImpactDetail = components['schemas']['ImpactedFileDetail']
export type ImpactAiExplanation = components['schemas']['ImpactAiExplanation']
type ImpactAiPreview = components['schemas']['ImpactAiPreview']
type Source = components['schemas']['SourceRange']

const explainError = (error: unknown) =>
  error instanceof Error ? error.message : 'Chưa kết nối được. Dữ liệu đã lưu vẫn được giữ.'

const basename = (path: string) => {
  const idx = path.lastIndexOf('/')
  return idx >= 0 ? path.slice(idx + 1) : path
}

const strengthMeta: Record<
  ImpactDetail['impact_strength'],
  { label: string; badgeClass: string; short: string }
> = {
  high: {
    label: 'Ưu tiên cao · Chạm hàm/lớp vừa sửa',
    badgeClass: 'is-high',
    short: 'Ưu tiên cao',
  },
  medium: {
    label: 'Mức trung bình · Cần xem qua',
    badgeClass: 'is-medium',
    short: 'Trung bình',
  },
  low: {
    label: 'Ưu tiên thấp · Chỉ dùng phần không đổi',
    badgeClass: 'is-low',
    short: 'Ưu tiên thấp',
  },
}

const aiRiskLabel: Record<ImpactAiExplanation['risk_assessment'], string> = {
  high: 'Mức chú ý cao',
  medium: 'Mức chú ý trung bình',
  low: 'Mức chú ý thấp',
}

interface ImpactInspectorProps {
  project: string
  commit: string
  base: string | null
  detail: ImpactDetail
  role: 'owner' | 'member'
  archived: boolean
  aiExplanation: ImpactAiExplanation | null
  onAiSaved: (item: ImpactAiExplanation) => void
  onBack: () => void
  onSelectSource?: (path: string) => void
}

export function ImpactInspector({
  project,
  commit,
  base,
  detail,
  role,
  archived,
  aiExplanation,
  onAiSaved,
  onBack,
  onSelectSource,
}: ImpactInspectorProps) {
  const [fullSource, setFullSource] = useState<{ key: string; value: Source } | null>(null)
  const [sourceBusy, setSourceBusy] = useState(false)
  const [sourceError, setSourceError] = useState('')

  const [preview, setPreview] = useState<ImpactAiPreview | null>(null)
  const [previewBusy, setPreviewBusy] = useState(false)
  const [generateBusy, setGenerateBusy] = useState(false)
  const [aiError, setAiError] = useState('')
  const [allowMetadata, setAllowMetadata] = useState(false)
  const [allowExcerpt, setAllowExcerpt] = useState(true)
  const [copiedCmd, setCopiedCmd] = useState(false)
  const dialogRef = useRef<HTMLDialogElement>(null)

  const sourceKey = `${commit}:${detail.path}`
  const isSourceVisible = fullSource?.key === sourceKey
  const strength = strengthMeta[detail.impact_strength]
  const matchedSet = new Set(detail.matched_changed_symbols ?? [])
  const pytestCommand = detail.is_test && detail.path.endsWith('.py') ? `pytest ${detail.path}` : ''

  async function copyPytest() {
    if (!pytestCommand) return
    try {
      await navigator.clipboard.writeText(pytestCommand)
      setCopiedCmd(true)
      window.setTimeout(() => setCopiedCmd(false), 2000)
    } catch {
      /* Clipboard unavailable in headless/non-HTTPS contexts. */
    }
  }

  useEffect(() => {
    const dialog = dialogRef.current
    if (!dialog) return
    if (preview && !dialog.open) {
      dialog.showModal()
    } else if (!preview && dialog.open) {
      dialog.close()
    }
  }, [preview])

  async function toggleFullSource() {
    if (sourceBusy) return
    if (isSourceVisible) {
      setFullSource(null)
      return
    }
    setSourceBusy(true)
    setSourceError('')
    try {
      const anchor = detail.evidence_line ?? 1
      const start = Math.max(1, anchor - 25)
      const end = start + 119
      const loaded = await productRequest<Source>(
        `/projects/${project}/snapshots/${commit}/source?path=${encodeURIComponent(detail.path)}&start=${start}&end=${end}`,
      )
      if (loaded.commit === commit && loaded.path === detail.path) {
        setFullSource({ key: sourceKey, value: loaded })
      }
    } catch (cause) {
      setSourceError(explainError(cause))
    } finally {
      setSourceBusy(false)
    }
  }

  async function openAiPreview() {
    if (previewBusy || archived) return
    setPreviewBusy(true)
    setAiError('')
    try {
      const result = await productRequest<ImpactAiPreview>(
        `/projects/${project}/impact-explanations/preview`,
        'POST',
        {
          commit,
          ...(base ? { base } : {}),
          source_path: detail.source_path,
          impacted_path: detail.path,
        },
      )
      if (result.existing) {
        onAiSaved(result.existing)
        setPreview(null)
        return
      }
      setAllowMetadata(false)
      setAllowExcerpt(true)
      setPreview(result)
    } catch (cause) {
      setAiError(explainError(cause))
    } finally {
      setPreviewBusy(false)
    }
  }

  async function confirmAiGenerate() {
    if (!preview || !allowMetadata || generateBusy) return
    setGenerateBusy(true)
    setAiError('')
    try {
      const saved = await productRequest<ImpactAiExplanation>(
        `/projects/${project}/impact-explanations`,
        'POST',
        {
          commit,
          ...(base ? { base } : {}),
          source_path: detail.source_path,
          impacted_path: detail.path,
          context_hash: preview.context_hash,
          allow_metadata_egress: allowMetadata,
          allow_excerpt_egress: allowExcerpt,
          idempotency_key: `impact-ai-${crypto.randomUUID().slice(0, 24)}`,
        },
      )
      onAiSaved(saved)
      setPreview(null)
    } catch (cause) {
      setAiError(explainError(cause))
    } finally {
      setGenerateBusy(false)
    }
  }

  return (
    <div className="impact-inspector" aria-label={`Chi tiết ảnh hưởng tới ${detail.path}`}>
      <div className="impact-inspector-nav">
        <button type="button" className="impact-back-btn" onClick={onBack}>
          ← Quay lại diff của {basename(detail.source_path)}
        </button>
        <div className="impact-inspector-actions">
          <button type="button" disabled={sourceBusy} onClick={() => void toggleFullSource()}>
            {sourceBusy
              ? 'Đang mở file…'
              : isSourceVisible
                ? 'Ẩn mã nguồn đầy đủ'
                : 'Xem toàn bộ file'}
          </button>
          <Link
            className="primary-button"
            title="Mở công cụ giả lập chỉnh sửa file này để xem trước ảnh hưởng lan truyền"
            to={`/app/projects/${project}/what-if?commit=${commit}&path=${encodeURIComponent(detail.path)}`}
          >
            Giả lập sửa file →
          </Link>
        </div>
      </div>

      <div className="impact-breadcrumb" role="region" aria-label="Ngữ cảnh lan truyền">
        <span className="impact-crumb-label">Ảnh hưởng từ</span>
        <button
          type="button"
          className="impact-crumb-source"
          onClick={() => (onSelectSource ? onSelectSource(detail.source_path) : onBack())}
          title={detail.source_path}
        >
          <strong>{basename(detail.source_path)}</strong>
          <code>{detail.source_path}</code>
          <small>file vừa sửa</small>
        </button>
        <span className="impact-crumb-arrow" aria-hidden="true">
          →
        </span>
        <div className="impact-crumb-target" title={detail.path}>
          <strong>{basename(detail.path)}</strong>
          <code>{detail.path}</code>
          <small>
            {detail.relation === 'direct'
              ? 'ảnh hưởng trực tiếp (1 bước)'
              : `ảnh hưởng gián tiếp (${detail.distance} bước)`}
          </small>
        </div>
      </div>

      {sourceError && <FormNotice error>{sourceError}</FormNotice>}
      {isSourceVisible && fullSource && (
        <pre
          className="repo-file-source-preview"
          tabIndex={0}
          aria-label={`Mã nguồn ${detail.path}`}
        >
          <code>{fullSource.value.content}</code>
        </pre>
      )}

      {/* Card 1: Chức năng & công dụng */}
      <section className="impact-card" aria-label="Chức năng và công dụng của file">
        <div className="impact-card-head">
          <h4>1. Chức năng & công dụng của file</h4>
          <div className="impact-pill-row">
            <span className={`impact-role-pill cat-${detail.role_category}`}>
              {detail.role_label}
            </span>
            {detail.is_test && <span className="impact-test-pill">Kiểm thử tự động</span>}
          </div>
        </div>
        <p className="impact-purpose-text">{detail.purpose_summary}</p>
        {(detail.top_symbols?.length ?? 0) > 0 && (
          <div className="impact-symbol-group">
            <span className="impact-meta-label">Thành phần chính trong file:</span>
            <ul className="impact-inline-chips">
              {detail.top_symbols!.map(sym => (
                <li key={sym}>
                  <code>{sym}</code>
                </li>
              ))}
            </ul>
          </div>
        )}
        <div className="impact-check-callout">
          <div>
            <strong>Gợi ý kiểm tra:</strong> {detail.suggested_check}
          </div>
          {pytestCommand && (
            <button type="button" className="impact-copy-cmd-btn" onClick={() => void copyPytest()}>
              {copiedCmd ? '✓ Đã sao chép lệnh' : '📋 Copy lệnh pytest'}
            </button>
          )}
        </div>
      </section>

      {/* Card 2: Tại sao thay đổi này ảnh hưởng đến file */}
      <section className="impact-card" aria-label="Lý do ảnh hưởng">
        <div className="impact-card-head">
          <h4>2. Tại sao thay đổi này ảnh hưởng đến file?</h4>
          <span className={`impact-strength-pill ${strength.badgeClass}`}>{strength.label}</span>
        </div>
        <p className="impact-reason-text">{detail.reason_text}</p>
        <p className="impact-muted-note">
          Lưu ý: Mức ưu tiên được tính từ phân tích mã tĩnh để bạn biết nên kiểm tra chỗ nào trước,
          không khẳng định file chắc chắn có lỗi hay không có lỗi khi chạy thực tế.
        </p>
        {((detail.source_changed_symbols?.length ?? 0) > 0 ||
          (detail.imported_symbols?.length ?? 0) > 0) && (
          <div className="impact-symbol-compare">
            <div>
              <span className="impact-meta-label">
                Hàm / lớp vừa đổi ở <code>{basename(detail.source_path)}</code>:
              </span>
              {(detail.source_changed_symbols?.length ?? 0) > 0 ? (
                <ul className="impact-inline-chips">
                  {detail.source_changed_symbols!.map(sym => (
                    <li key={sym} className="is-changed">
                      <code>{sym}</code>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="impact-muted-note">Thay đổi ở mức toàn file (ngoài thân hàm/lớp).</p>
              )}
            </div>
            <div>
              <span className="impact-meta-label">
                Hàm / lớp file này nhập từ{' '}
                <code>
                  {detail.hop_steps && detail.hop_steps.length > 0
                    ? basename(detail.hop_steps[detail.hop_steps.length - 1]!.from_path)
                    : basename(detail.source_path)}
                </code>
                :
              </span>
              {(detail.imported_symbols?.length ?? 0) > 0 ? (
                <ul className="impact-inline-chips">
                  {detail.imported_symbols!.map(sym => (
                    <li key={sym} className={matchedSet.has(sym) ? 'is-matched' : 'is-unchanged'}>
                      <code>{sym}</code>
                      {matchedSet.has(sym) ? ' · vừa sửa' : ' · không đổi'}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="impact-muted-note">Nhập nguyên file (chưa thu hẹp theo tên hàm/lớp).</p>
              )}
            </div>
          </div>
        )}
      </section>

      {/* Card 3: Stepper cho ảnh hưởng qua nhiều bước */}
      {(detail.hop_steps?.length ?? 0) > 0 && (
        <section className="impact-card" aria-label="Chuỗi lan truyền từng chặng">
          <div className="impact-card-head">
            <h4>3. Chuỗi lan truyền từng chặng ({detail.hop_steps!.length} bước)</h4>
            {detail.via_hub && (
              <span className="impact-hub-pill">Qua cầu nối Hub: {basename(detail.via_hub)}</span>
            )}
          </div>
          <ol className="impact-stepper">
            {detail.hop_steps!.map(step => {
              const isBrokenStep = step.explanation.includes('KHÔNG nằm trong phần vừa sửa')
              return (
                <li
                  key={step.step}
                  className={
                    step.is_hub ? 'is-hub-step' : isBrokenStep ? 'is-broken-step' : undefined
                  }
                >
                  <span className="impact-step-index">Bước {step.step}</span>
                  <div className="impact-step-body">
                    <div className="impact-step-route">
                      <code>{step.from_path}</code>
                      <span aria-hidden="true">→</span>
                      <code>{step.to_path}</code>
                      {step.line != null && <small>dòng {step.line}</small>}
                      {step.is_hub && <span className="impact-hub-pill">Cầu nối trung tâm (Hub)</span>}
                      {isBrokenStep && (
                        <span className="impact-broken-pill">Đứt mạch · Không chạm phần sửa</span>
                      )}
                    </div>
                    <p>{step.explanation}</p>
                    {(step.imported_symbols?.length ?? 0) > 0 && (
                      <ul className="impact-inline-chips">
                        {step.imported_symbols!.map(sym => (
                          <li key={sym}>
                            <code>{sym}</code>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </li>
              )
            })}
          </ol>
        </section>
      )}

      {/* Card 4: Bằng chứng ngữ cảnh ±3 dòng & vị trí sử dụng */}
      <section className="impact-card" aria-label="Bằng chứng mã nguồn và vị trí sử dụng">
        <div className="impact-card-head">
          <h4>
            {(detail.hop_steps?.length ?? 0) > 0 ? '4.' : '3.'} Bằng chứng ngữ cảnh & vị trí sử dụng
          </h4>
          {detail.evidence_line != null && (
            <span className="repo-count-chip">Dòng import {detail.evidence_line}</span>
          )}
        </div>
        {(detail.evidence_context?.length ?? 0) > 0 ? (
          <div className="impact-code-box" role="region" aria-label="Ngữ cảnh xung quanh dòng import">
            {detail.evidence_context!.map(item => (
              <div
                key={item.line}
                className={`impact-code-line${item.highlighted ? ' is-highlighted' : ''}`}
              >
                <span className="impact-line-no">{item.line}</span>
                <code>{item.text || ' '}</code>
              </div>
            ))}
          </div>
        ) : (
          <p className="impact-muted-note">
            Chưa có trích đoạn ngữ cảnh dòng import (dữ liệu phân tích cũ hoặc file ngoài phạm vi đọc).
          </p>
        )}

        {(detail.usage_lines?.length ?? 0) > 0 && (
          <div className="impact-usages">
            <span className="impact-meta-label">
              Vị trí sử dụng thực tế trong thân file ({detail.usage_lines!.length}):
            </span>
            <ul>
              {detail.usage_lines!.map((u, idx) => (
                <li key={`${u.line}:${u.symbol}:${idx}`}>
                  <div className="impact-usage-meta">
                    <span className="repo-count-chip">Dòng {u.line}</span>
                    <code className="impact-usage-sym">{u.symbol}</code>
                    {u.enclosing_scope && (
                      <small>
                        trong <code>{u.enclosing_scope}</code>
                      </small>
                    )}
                  </div>
                  <code className="impact-usage-snippet">{u.snippet}</code>
                </li>
              ))}
            </ul>
          </div>
        )}
      </section>

      {/* Card 5: Phase 2 — Giải thích sâu bằng AI dùng chung */}
      <section className="impact-card impact-ai-card" aria-label="Giải thích sâu bằng AI dùng chung">
        <div className="impact-card-head">
          <h4>
            {(detail.hop_steps?.length ?? 0) > 0 ? '5.' : '4.'} Giải thích sâu bằng AI (dùng chung cho nhóm)
          </h4>
          {aiExplanation && (
            <span className={`impact-strength-pill is-${aiExplanation.risk_assessment}`}>
              {aiRiskLabel[aiExplanation.risk_assessment]}
            </span>
          )}
        </div>

        {aiError && <FormNotice error>{aiError}</FormNotice>}

        {aiExplanation ? (
          <div className="impact-ai-saved">
            <div className="impact-ai-meta">
              <span>
                Đã tự động lưu · {aiExplanation.provider} ({aiExplanation.model})
              </span>
              <time dateTime={aiExplanation.created_at}>
                {new Date(aiExplanation.created_at).toLocaleString('vi-VN')}
              </time>
            </div>
            <div className="impact-ai-block">
              <strong>Vai trò & công dụng:</strong>
              <p>{aiExplanation.role_summary}</p>
            </div>
            <div className="impact-ai-block">
              <strong>Tác động cụ thể từ thay đổi:</strong>
              <p>{aiExplanation.why_impacted}</p>
            </div>
            <div className="impact-ai-block">
              <strong>Đánh giá mức độ chú ý:</strong>
              <p>{aiExplanation.risk_reason}</p>
            </div>
            {(aiExplanation.what_to_test?.length ?? 0) > 0 && (
              <div className="impact-ai-block">
                <strong>Kịch bản cần kiểm tra:</strong>
                <ul>
                  {aiExplanation.what_to_test!.map((item, idx) => (
                    <li key={idx}>{item}</li>
                  ))}
                </ul>
              </div>
            )}
            {(aiExplanation.evidence_paths?.length ?? 0) > 0 && (
              <div className="impact-symbol-group">
                <span className="impact-meta-label">File bằng chứng AI tham chiếu:</span>
                <ul className="impact-inline-chips">
                  {aiExplanation.evidence_paths!.map(p => (
                    <li key={p}>
                      <code>{p}</code>
                    </li>
                  ))}
                </ul>
              </div>
            )}
            {(aiExplanation.limitations?.length ?? 0) > 0 && (
              <details className="impact-ai-limits">
                <summary>Giới hạn phân tích AI ({aiExplanation.limitations!.length})</summary>
                <ul>
                  {aiExplanation.limitations!.map((item, idx) => (
                    <li key={idx}>{item}</li>
                  ))}
                </ul>
              </details>
            )}
          </div>
        ) : role === 'owner' ? (
          <div className="impact-ai-cta">
            <p>
              Nhờ AI đọc trích đoạn diff và ngữ cảnh ±3 dòng đã lọc bí mật để phân tích sâu mối liên hệ
              này. Kết quả sẽ <strong>tự động lưu</strong> để toàn bộ thành viên trong dự án cùng đọc
              miễn phí mà không gọi AI lại.
            </p>
            <button
              type="button"
              className="primary-button"
              disabled={previewBusy || archived}
              onClick={() => void openAiPreview()}
            >
              {previewBusy
                ? 'Đang chuẩn bị xem trước…'
                : '✨ Nhờ AI giải thích sâu mối liên hệ này'}
            </button>
          </div>
        ) : (
          <p className="impact-muted-note">
            Chưa có bản giải thích AI dùng chung cho mối liên hệ này. Chủ dự án có thể tạo bản giải thích
            AI để cả nhóm cùng xem.
          </p>
        )}
      </section>

      {/* Consent Preview Modal */}
      <dialog
        ref={dialogRef}
        className="confirm-dialog impact-ai-dialog"
        aria-labelledby="impact-ai-dialog-title"
        onCancel={event => {
          event.preventDefault()
          if (!generateBusy) setPreview(null)
        }}
      >
        {preview && (
          <div className="impact-ai-dialog-body">
            <h3 id="impact-ai-dialog-title">Xác nhận dữ liệu gửi AI giải thích ảnh hưởng</h3>
            <p className="impact-ai-dialog-meta">
              Nhà cung cấp: <strong>{preview.provider}</strong> · Mô hình:{' '}
              <code>{preview.model}</code> · Dung lượng gói: <strong>{preview.bytes} byte</strong>
            </p>
            <div className="impact-ai-dialog-files">
              <strong>File nằm trong ngữ cảnh ({preview.files?.length ?? 0}):</strong>
              <ul>
                {(preview.files ?? []).map(f => (
                  <li key={f}>
                    <code>{f}</code>
                  </li>
                ))}
              </ul>
            </div>
            {(preview.limitations?.length ?? 0) > 0 && (
              <ul className="impact-ai-dialog-limits">
                {preview.limitations!.map((item, idx) => (
                  <li key={idx}>{item}</li>
                ))}
              </ul>
            )}
            <label className="impact-consent-check">
              <input
                type="checkbox"
                checked={allowMetadata}
                onChange={e => setAllowMetadata(e.target.checked)}
              />
              <span>
                Tôi đồng ý gửi tên file, symbol đã đổi và cấu trúc phụ thuộc ở trên cho{' '}
                {preview.provider}.
              </span>
            </label>
            <label className="impact-consent-check">
              <input
                type="checkbox"
                checked={allowExcerpt}
                onChange={e => setAllowExcerpt(e.target.checked)}
              />
              <span>
                Cho phép gửi kèm trích đoạn diff ngắn và ngữ cảnh ±3 dòng (đã tự động ẩn bí mật).
              </span>
            </label>
            {aiError && <FormNotice error>{aiError}</FormNotice>}
            <div className="dialog-actions">
              <button
                type="button"
                disabled={generateBusy}
                onClick={() => {
                  setPreview(null)
                  setAiError('')
                }}
              >
                Hủy
              </button>
              <button
                type="button"
                className="primary-button"
                disabled={!allowMetadata || generateBusy}
                onClick={() => void confirmAiGenerate()}
              >
                {generateBusy
                  ? 'AI đang phân tích & lưu…'
                  : 'Xác nhận tạo & tự động lưu cho nhóm'}
              </button>
            </div>
          </div>
        )}
      </dialog>
    </div>
  )
}
