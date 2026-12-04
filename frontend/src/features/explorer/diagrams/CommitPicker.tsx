import { useId, useState } from 'react'
import type { components } from '../../../types/generated'

type Commit = components['schemas']['RepositoryCommit']
type PullRequest = components['schemas']['RepositoryPullRequest']

export function CommitPicker({
  value,
  commits,
  pullRequests = [],
  onChange,
  label = '10 phiên bản gần nhất',
  disabled = false,
}: {
  value: string
  commits: Commit[]
  pullRequests?: PullRequest[]
  onChange: (sha: string) => void
  label?: string
  disabled?: boolean
}) {
  const id = useId()
  const [custom, setCustom] = useState('')
  const recentCommits = commits.slice(0, 10)
  const commitShas = new Set(recentCommits.map(item => item.sha))
  const openPrs = pullRequests.filter(pr => !commitShas.has(pr.head_sha))
  const isKnownValue = commitShas.has(value) || openPrs.some(pr => pr.head_sha === value)

  const renderCommitOptions = () =>
    recentCommits.map(item => {
      const who = item.author_login ? `@${item.author_login}` : item.author_name || ''
      return (
        <option key={item.sha} value={item.sha}>
          {item.message || 'Không có mô tả'}
          {who ? ` · ${who}` : ''} ·{' '}
          {item.date && !Number.isNaN(Date.parse(item.date))
            ? new Date(item.date).toLocaleDateString('vi-VN')
            : 'Chưa rõ ngày'}{' '}
          · {item.sha.slice(0, 8)}
        </option>
      )
    })

  return (
    <div className="repo-version-picker">
      <label htmlFor={id}>{label}</label>
      <select id={id} value={value} disabled={disabled} onChange={e => onChange(e.target.value)}>
        {!value && <option value="">Chọn phiên bản…</option>}
        {value && !isKnownValue && <option value={value}>{value.slice(0, 10)} · Phiên bản đang xem</option>}
        {openPrs.length > 0 ? (
          <>
            <optgroup label="Pull Requests đang mở (chưa merge)">
              {openPrs.map(pr => (
                <option key={`pr-${pr.number}-${pr.head_sha}`} value={pr.head_sha}>
                  PR #{pr.number} · {pr.title}
                  {pr.draft ? ' [Nháp]' : ''}
                  {pr.author_login ? ` · @${pr.author_login}` : ''} · {pr.head_ref} → {pr.base_ref} ·{' '}
                  {pr.head_sha.slice(0, 8)}
                </option>
              ))}
            </optgroup>
            <optgroup label="10 phiên bản gần nhất (nhánh chính)">{renderCommitOptions()}</optgroup>
          </>
        ) : (
          renderCommitOptions()
        )}
      </select>
      <details>
        <summary>Nhập mã phiên bản khác</summary>
        <div className="repo-custom-commit">
          <label htmlFor={`${id}-custom`}>Mã commit đầy đủ</label>
          <input
            id={`${id}-custom`}
            value={custom}
            onChange={e => setCustom(e.target.value)}
            maxLength={40}
            spellCheck={false}
            aria-invalid={custom.length > 0 && !/^[0-9a-f]{40}$/.test(custom)}
            onKeyDown={e => {
              if (e.key === 'Enter') {
                e.preventDefault()
                if (/^[0-9a-f]{40}$/.test(custom)) onChange(custom)
              }
            }}
          />
          <button type="button" disabled={disabled || !/^[0-9a-f]{40}$/.test(custom)} onClick={() => onChange(custom)}>
            Mở phiên bản
          </button>
        </div>
      </details>
    </div>
  )
}
