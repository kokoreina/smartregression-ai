import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { Link, Navigate, Outlet, useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import type { components } from '../../types/generated'
import { accountApi, AccountError, productRequest, type CurrentUser } from './authClient'
import { useAuth } from './authContext'
import {
  broadcastAuthEvent,
  isSafeOAuthAuthorizeUrl,
  markOAuthPending,
  subscribeAuthEvents,
} from './tabSession'
import { ThemeToggle } from '../../components/ThemeToggle'
import { BrandLogo } from '../../components/BrandLogo'
import { RepositoryArtwork } from './RepositoryArtwork'
import { notifyRefresh } from '../projects/notificationEvents'

type PendingInvite = components['schemas']['PendingInviteView']
type InviteAcceptResult = components['schemas']['InviteAcceptResult']
type AccountTab = 'profile' | 'password' | 'connections' | 'invites'

const OAUTH_ERROR_LABELS: Record<string, string> = {
  github_cancelled: 'Bạn đã hủy đăng nhập bằng GitHub.',
  github_not_configured: 'Chưa cấu hình GitHub OAuth trên máy chủ.',
  github_email_unverified: 'Tài khoản GitHub chưa có email đã xác thực để đăng nhập trực tiếp.',
  github_oauth_exchange_failed: 'Không xác thực được với GitHub. Hãy thử lại.',
  github_failed: 'Chưa thể hoàn tất đăng nhập bằng GitHub. Hãy thử lại.',
  google_cancelled: 'Bạn đã hủy đăng nhập bằng Google.',
  google_not_configured: 'Chưa cấu hình Google OAuth trên máy chủ.',
  google_email_unverified: 'Email Google chưa được xác thực.',
  google_oauth_exchange_failed: 'Không xác thực được với Google. Hãy thử lại.',
  google_failed: 'Chưa thể hoàn tất đăng nhập bằng Google. Hãy thử lại.',
  invalid_state: 'Phiên xác thực OAuth đã hết hạn. Hãy bấm đăng nhập lại.',
}

export function FormNotice({ error = false, children, id }: { error?: boolean; children: ReactNode; id?: string }) {
  return <div id={id} className={`form-notice ${error ? 'is-error' : ''}`} role={error ? 'alert' : 'status'}>{children}</div>
}

const PASSWORD_RULES = [
  { id: 'len', label: 'Tối thiểu 8 ký tự (8–128)', test: (v: string) => v.length >= 8 && v.length <= 128 },
  { id: 'upper', label: 'Chữ cái viết hoa (A–Z)', test: (v: string) => /[A-Z]/.test(v) },
  { id: 'lower', label: 'Chữ cái viết thường (a–z)', test: (v: string) => /[a-z]/.test(v) },
  { id: 'digit', label: 'Chữ số (0–9)', test: (v: string) => /[0-9]/.test(v) },
  { id: 'special', label: 'Ký tự đặc biệt (!@#$%&*...)', test: (v: string) => /[^A-Za-z0-9\s]/.test(v) },
] as const

function isStrongPassword(value: string): boolean {
  return PASSWORD_RULES.every(rule => rule.test(value))
}

export function PasswordField({ name = 'password', label = 'Mật khẩu', current = false, confirm = false, invalid = false, describedBy }: {
  name?: string; label?: string; current?: boolean; confirm?: boolean; invalid?: boolean; describedBy?: string
}) {
  const [visible, setVisible] = useState(false)
  const [draft, setDraft] = useState('')
  const showRules = !current && !confirm
  return <div className="field"><label htmlFor={name}>{label}</label>
    <div className="password-field"><input id={name} name={name} type={visible ? 'text' : 'password'} required
      minLength={current ? 1 : 8} maxLength={128} autoComplete={current ? 'current-password' : 'new-password'}
      onChange={showRules ? e => setDraft(e.target.value) : undefined}
      aria-invalid={invalid || undefined} aria-describedby={describedBy ?? (showRules ? `${name}-hint` : undefined)} />
      <button type="button" aria-label={`${visible ? 'Ẩn' : 'Hiện'} ${label.toLowerCase()}`}
        aria-pressed={visible} onClick={() => setVisible(!visible)}>{visible ? 'Ẩn' : 'Hiện'}</button></div>
    {showRules && (
      <ul id={`${name}-hint`} className="password-rules" aria-label="Yêu cầu mật khẩu">
        {PASSWORD_RULES.map(rule => {
          const ok = rule.test(draft)
          return (
            <li key={rule.id} className={draft ? (ok ? 'is-met' : 'is-missing') : ''}>
              <span aria-hidden="true">{ok ? '✓' : '•'}</span>
              <span>{rule.label}</span>
            </li>
          )
        })}
      </ul>
    )}
  </div>
}

export function SessionGate({ verified = false }: { verified?: boolean }) {
  const { state, refresh } = useAuth()
  if (state.kind === 'loading') return <FormNotice>Đang kiểm tra phiên đăng nhập…</FormNotice>
  if (state.kind === 'unavailable') return <div className="auth-card"><FormNotice error>{state.message}</FormNotice>
    <button onClick={() => void refresh()}>Thử kết nối lại</button><Link to="/login">Đến đăng nhập</Link></div>
  if (state.kind !== 'user') return <Navigate to="/login" replace />
  if (verified && !state.user.verified) return <Navigate to="/check-email" replace />
  return <Outlet />
}

export function AuthFrame({ children }: { children: ReactNode }) {
  return <div className="auth-layout"><section className="auth-story" aria-label="SmartRegression">
    <Link to="/" className="brand"><span className="brand-mark brand-mark-svg"><BrandLogo size={40} /></span><span>SmartRegression AI</span></Link>
    <div className="auth-story-content">
    <p className="eyebrow">HIỂU REPO · HIỂU THAY ĐỔI</p>
      <h2>Mỗi thay đổi.<br />Một góc nhìn rõ hơn.</h2>
    <p>Khám phá cấu trúc, quan hệ phụ thuộc và bằng chứng phân tích trong một không gian làm việc.</p>
    <RepositoryArtwork />
    </div><p className="auth-story-footer">Cấu trúc mã nguồn <span aria-hidden="true">/</span> Phân tích tác động <span aria-hidden="true">/</span> Bằng chứng</p>
  </section><main id="main-content" className="auth-main"><div className="auth-appearance"><ThemeToggle /></div>{children}<p className="auth-main-footer">Không gian làm việc cho những thay đổi có cơ sở.</p></main></div>
}

type Kind = 'login' | 'register' | 'forgot' | 'verify' | 'reset' | 'check'
const headings: Record<Kind, string> = { login: 'Chào mừng trở lại', register: 'Tạo tài khoản',
  forgot: 'Khôi phục mật khẩu', verify: 'Xác thực email', reset: 'Đặt mật khẩu mới', check: 'Kiểm tra hộp thư' }

function GoogleGlyph() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" focusable="false">
      <path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" />
      <path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" />
      <path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" />
      <path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" />
    </svg>
  )
}

function GithubGlyph() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" focusable="false">
      <path fillRule="evenodd" clipRule="evenodd" d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.53 1.032 1.53 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0112 6.844c.85.004 1.705.115 2.504.337 1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.019 10.019 0 0022 12.017C22 6.484 17.522 2 12 2z" />
    </svg>
  )
}

export function AuthForm({ kind }: { kind: Kind }) {
  const { state, accept, clear, refresh } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [searchParams, setSearchParams] = useSearchParams()
  const oauthErrorParam = searchParams.get('oauth_error')
  const [busy, setBusy] = useState(false)
  const [oauthBusy, setOauthBusy] = useState<'google' | 'github' | null>(null)
  const [error, setError] = useState(() => (oauthErrorParam ? (OAUTH_ERROR_LABELS[oauthErrorParam] ?? 'Đăng nhập OAuth chưa hoàn tất.') : ''))
  const [credentialsRejected, setCredentialsRejected] = useState(false)
  const [message, setMessage] = useState('')
  const [oauthNotice, setOauthNotice] = useState('')
  const [token, setToken] = useState('')
  const inFlight = useRef(false)
  const active = useRef(true)
  const fragmentRead = useRef(false)
  useEffect(() => {
    if (!oauthErrorParam) return
    const next = new URLSearchParams(searchParams)
    next.delete('oauth_error')
    setSearchParams(next, { replace: true })
  }, [oauthErrorParam, searchParams, setSearchParams])
  useEffect(() => {
    active.current = true
    if (!fragmentRead.current && (kind === 'verify' || kind === 'reset')) {
      fragmentRead.current = true
      const value = new URLSearchParams(window.location.hash.slice(1)).get('token') ?? ''
      setToken(value.length <= 256 ? value : '')
      window.history.replaceState(window.history.state, '', window.location.pathname + window.location.search)
    }
    return () => { active.current = false }
  }, [kind])

  async function startSocialLogin(provider: 'google' | 'github') {
    if (inFlight.current || oauthBusy) return
    inFlight.current = true
    setOauthBusy(provider)
    setOauthNotice('')
    setError('')
    try {
      const result = provider === 'github'
        ? await accountApi.startGithubLogin()
        : await accountApi.startGoogleLogin()
      if (!isSafeOAuthAuthorizeUrl(result.authorize_url, provider)) {
        throw new Error('Địa chỉ chuyển hướng OAuth không hợp lệ.')
      }
      markOAuthPending()
      window.location.assign(result.authorize_url)
    } catch (cause) {
      if (active.current) {
        setOauthNotice(cause instanceof Error ? cause.message : 'Chưa khởi tạo được đăng nhập liên kết.')
        inFlight.current = false
        setOauthBusy(null)
      }
    }
  }

  const userEmail = state.kind === 'user' ? state.user.email : ''
  const fromRegistration: unknown = location.state
  const email = userEmail || (typeof fromRegistration === 'object' && fromRegistration !== null
    && 'email' in fromRegistration && typeof fromRegistration.email === 'string' ? fromRegistration.email : '')
  const navigationMessage = typeof fromRegistration === 'object' && fromRegistration !== null
    && 'message' in fromRegistration && typeof fromRegistration.message === 'string' ? fromRegistration.message : ''

  useEffect(() => {
    if (kind !== 'check') return
    let stopped = false
    let checking = false
    const goToLogin = () => {
      if (stopped || !active.current) return
      stopped = true
      navigate('/login', {
        replace: true,
        state: {
          ...(email ? { email } : {}),
          message: 'Email đã được xác thực. Bạn có thể đăng nhập.',
        },
      })
    }
    const checkServerStatus = () => {
      if (stopped || checking || document.visibilityState === 'hidden') return
      checking = true
      void accountApi.verificationStatus()
        .then(res => {
          if (res.verified) goToLogin()
        })
        .catch(() => undefined)
        .finally(() => { checking = false })
    }
    const unsubscribe = subscribeAuthEvents(eventKind => {
      if (eventKind === 'email-verified') goToLogin()
    })
    const onFocusOrVisible = () => {
      if (document.visibilityState === 'visible') checkServerStatus()
    }
    checkServerStatus()
    const timer = window.setInterval(checkServerStatus, 3000)
    window.addEventListener('focus', onFocusOrVisible)
    document.addEventListener('visibilitychange', onFocusOrVisible)
    return () => {
      stopped = true
      unsubscribe()
      window.clearInterval(timer)
      window.removeEventListener('focus', onFocusOrVisible)
      document.removeEventListener('visibilitychange', onFocusOrVisible)
    }
  }, [kind, email, navigate])

  if ((kind === 'login' || kind === 'register') && state.kind === 'user') {
    return <Navigate to={state.user.verified ? '/app' : '/check-email'} replace />
  }
  if (kind === 'check' && state.kind === 'user' && state.user.verified) {
    return <Navigate to="/app" replace />
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (inFlight.current) return
    const form = event.currentTarget
    const data = new FormData(form)
    const value = (name: string) => String(data.get(name) ?? '')
    if ((kind === 'register' || kind === 'reset') && !isStrongPassword(value('password'))) {
      setError('Mật khẩu phải từ 8 ký tự trở lên và có ít nhất 1 chữ hoa, 1 chữ thường, 1 chữ số và 1 ký tự đặc biệt.')
      form.querySelector<HTMLInputElement>('[name=password]')?.focus(); return
    }
    if ((kind === 'register' || kind === 'reset') && value('password') !== value('confirm')) {
      setError('Hai mật khẩu chưa khớp.'); form.querySelector<HTMLInputElement>('[name=confirm]')?.focus(); return
    }
    setError(''); setCredentialsRejected(false); setMessage(''); setBusy(true); inFlight.current = true
    try {
      if (kind === 'login') {
        const user = await accountApi.login({ email: value('email'), password: value('password') })
        if (!active.current) return
        accept(user); navigate(user.verified ? '/app' : '/check-email', { replace: true })
      } else if (kind === 'register') {
        await accountApi.register({ email: value('email'), password: value('password'), display_name: value('display_name') })
        if (active.current) navigate('/check-email', { replace: true, state: { email: value('email') } })
      } else {
        const result = kind === 'forgot' ? await accountApi.forgot({ email: value('email') })
          : kind === 'check' ? await accountApi.resend({ email: value('email') })
          : kind === 'verify' ? await accountApi.verify(token)
          : await accountApi.reset({ token, password: value('password') })
        if (!active.current) return
        setMessage(result.message)
        if (kind === 'reset') {
          setToken('')
          form.reset()
          clear()
        } else if (kind === 'verify') {
          setToken('')
          form.reset()
          broadcastAuthEvent('email-verified')
          if (state.kind === 'user') {
            await refresh()
          }
          if (active.current) {
            navigate('/login', {
              replace: true,
              state: { message: result.message || 'Email đã được xác thực. Bạn có thể đăng nhập.' },
            })
          }
        }
      }
    } catch (cause) {
      if (active.current) {
        setError(cause instanceof Error ? cause.message : 'Yêu cầu chưa hoàn tất.')
        setCredentialsRejected(kind === 'login' && cause instanceof AccountError && cause.code === 'invalid_credentials')
      }
    } finally { inFlight.current = false; if (active.current) setBusy(false) }
  }

  const needsLink = kind === 'verify' || kind === 'reset'
  const showSocial = kind === 'login' || kind === 'register'
  return <AuthFrame><section className="auth-card" aria-labelledby="auth-title">
    <p className="eyebrow">TÀI KHOẢN SMARTREGRESSION</p><h1 id="auth-title">{headings[kind]}</h1>
    {kind === 'login' && <p className="auth-intro">Nhập email và mật khẩu để vào không gian phân tích của bạn.</p>}
    {kind === 'register' && <p className="auth-intro">Tạo tài khoản mới để lưu dự án, phân tích ảnh hưởng và cộng tác nhóm.</p>}
    {kind === 'check' && <p>Yêu cầu đã được tiếp nhận. Kiểm tra Inbox và Spam. Tài khoản chỉ được xác thực sau khi bạn xác nhận liên kết trong email.</p>}
    {kind === 'verify' && <p>Bấm xác nhận bên dưới để sử dụng liên kết. Việc mở trang chưa xác thực tài khoản.</p>}
    {kind === 'forgot' && <p>Nếu email phù hợp với tài khoản, hệ thống sẽ thử gửi liên kết khôi phục.</p>}
    {state.kind === 'unavailable' && <FormNotice error>{state.message}</FormNotice>}
    {navigationMessage && <FormNotice>{navigationMessage}</FormNotice>}
    {error && kind !== 'login' && <FormNotice error>{error}</FormNotice>}{message && <FormNotice>{message}</FormNotice>}
    {needsLink && !token && !message && <FormNotice error>Không có liên kết hợp lệ. Hãy mở lại liên kết từ email hoặc yêu cầu email mới.</FormNotice>}
    <form className="account-form" onSubmit={submit} aria-busy={busy}>
      {kind === 'register' && <div className="field"><label htmlFor="display_name">Tên hiển thị</label><input id="display_name" name="display_name" required maxLength={80} autoComplete="name" /></div>}
      {!needsLink && <div className="field"><label htmlFor="email">Email</label><input key={email} id="email" name="email" type="email" defaultValue={email} required maxLength={254} autoComplete="username" readOnly={kind === 'check' && !!userEmail} aria-invalid={credentialsRejected || undefined} aria-describedby={credentialsRejected ? 'auth-login-error' : undefined} /></div>}
      {(kind === 'login' || kind === 'register' || kind === 'reset') && <PasswordField current={kind === 'login'} invalid={credentialsRejected} describedBy={credentialsRejected ? 'auth-login-error' : undefined} />}
      {(kind === 'register' || kind === 'reset') && <PasswordField name="confirm" label="Nhập lại mật khẩu" confirm />}
      {kind === 'login' && error && <FormNotice error id="auth-login-error">{error}</FormNotice>}
      {showSocial ? (
        <div className="auth-action-row">
          <button className="primary-button" disabled={busy} type="submit">
            {busy && <span className="auth-submit-spinner" aria-hidden="true" />}
            {busy ? 'Đang xử lý…' : kind === 'login' ? 'Đăng nhập' : 'Tạo tài khoản'}
          </button>
          <Link className="auth-secondary-btn" to={kind === 'login' ? '/register' : '/login'}>
            {kind === 'login' ? 'Tạo tài khoản' : 'Đăng nhập'}
          </Link>
        </div>
      ) : (
        <button className="primary-button" disabled={busy || (needsLink && !token)} type="submit">
          {busy && <span className="auth-submit-spinner" aria-hidden="true" />}
          {busy ? 'Đang xử lý…' : ({ forgot: 'Yêu cầu liên kết khôi phục', verify: 'Xác nhận email', reset: 'Đặt lại mật khẩu', check: 'Yêu cầu gửi lại email' })[kind]}
        </button>
      )}
    </form>
    {showSocial && (
      <div className="auth-oauth-block">
        <div className="auth-divider" aria-hidden="true"><span>hoặc tiếp tục với</span></div>
        <div className="auth-oauth-grid">
          <button
            type="button"
            className="auth-oauth-btn"
            disabled={busy || oauthBusy !== null}
            onClick={() => void startSocialLogin('google')}
          >
            <GoogleGlyph />
            <span>{oauthBusy === 'google' ? 'Đang chuyển tới Google…' : 'Google'}</span>
          </button>
          <button
            type="button"
            className="auth-oauth-btn"
            disabled={busy || oauthBusy !== null}
            onClick={() => void startSocialLogin('github')}
          >
            <GithubGlyph />
            <span>{oauthBusy === 'github' ? 'Đang chuyển tới GitHub…' : 'GitHub'}</span>
          </button>
        </div>
        {oauthNotice && (
          <div className="auth-oauth-notice" role="status">
            {oauthNotice}
          </div>
        )}
      </div>
    )}
    <nav className="auth-links" aria-label="Liên kết tài khoản">
      {!showSocial && <Link to="/login">Đăng nhập</Link>}
      {kind === 'login' && <><Link to="/forgot-password">Quên mật khẩu?</Link><Link to="/">← Về trang chủ</Link></>}
      {kind === 'register' && <Link to="/">← Về trang chủ</Link>}
      {kind === 'forgot' && <Link to="/">← Về trang chủ</Link>}
      {needsLink && <Link to={kind === 'reset' ? '/forgot-password' : '/check-email'}>Yêu cầu email mới</Link>}
      {kind === 'check' && state.kind === 'user' && <Link to="/app/account">Tài khoản</Link>}
    </nav>
  </section></AuthFrame>
}

export function AccountView({ user }: { user: CurrentUser }) {
  const { accept, clear } = useAuth()
  const navigate = useNavigate()
  const [searchParams, setSearchParams] = useSearchParams()
  const oauthParam = searchParams.get('github_oauth')
  const rawTab = searchParams.get('tab')
  const activeTab: AccountTab = rawTab === 'password' || rawTab === 'connections' || rawTab === 'invites' ? rawTab : 'profile'
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState(() =>
    oauthParam === 'verified' ? 'Đã xác thực và liên kết tài khoản GitHub qua OAuth thành công.' : '',
  )
  const [error, setError] = useState(() =>
    oauthParam === 'cancelled'
      ? 'Bạn đã hủy xác thực trên GitHub.'
      : oauthParam === 'invalid_state'
        ? 'Phiên xác thực GitHub đã hết hạn hoặc không hợp lệ. Hãy bấm xác thực lại.'
        : oauthParam === 'not_configured'
          ? 'Chưa cấu hình GitHub OAuth App trên máy chủ.'
          : oauthParam && oauthParam !== 'verified'
            ? 'Không thể hoàn tất xác thực GitHub. Vui lòng thử lại.'
            : '',
  )
  const inFlight = useRef(false)
  const [githubDraft, setGithubDraft] = useState<string | null>(null)
  const [githubBusy, setGithubBusy] = useState(false)
  const [invites, setInvites] = useState<PendingInvite[]>([])
  const [invitesLoaded, setInvitesLoaded] = useState(false)
  const [inviteBusyId, setInviteBusyId] = useState('')
  const [copiedId, setCopiedId] = useState(false)
  const active = useRef(true)
  useEffect(() => { active.current = true; return () => { active.current = false } }, [])
  useEffect(() => {
    if (!oauthParam) return
    const next = new URLSearchParams(searchParams)
    next.delete('github_oauth')
    next.set('tab', 'connections')
    setSearchParams(next, { replace: true })
    if (oauthParam === 'verified') {
      void accountApi.me().then(fresh => {
        if (active.current) {
          accept(fresh)
          setGithubDraft(null)
        }
      }).catch(() => undefined)
    }
  }, [accept, oauthParam, searchParams, setSearchParams])
  useEffect(() => {
    if (activeTab !== 'invites' || !user.verified) return
    let cancelled = false
    productRequest<PendingInvite[]>('/invites/pending')
      .then(list => {
        if (!cancelled) {
          setInvites(list)
          setInvitesLoaded(true)
        }
      })
      .catch(() => {
        if (!cancelled) setInvitesLoaded(true)
      })
    return () => { cancelled = true }
  }, [activeTab, user.verified])

  function selectTab(nextTab: AccountTab) {
    setError('')
    setMessage('')
    const next = new URLSearchParams(searchParams)
    if (nextTab === 'profile') next.delete('tab')
    else next.set('tab', nextTab)
    setSearchParams(next, { replace: true })
  }

  async function startGithubVerify() {
    if (inFlight.current || githubBusy) return
    setGithubBusy(true); inFlight.current = true; setError(''); setMessage('')
    try {
      const result = await accountApi.startGithubOAuth()
      if (!isSafeOAuthAuthorizeUrl(result.authorize_url, 'github')) {
        throw new Error('Địa chỉ chuyển hướng GitHub OAuth không hợp lệ.')
      }
      window.location.assign(result.authorize_url)
    } catch (cause) {
      if (active.current) {
        setError(cause instanceof Error ? cause.message : 'Chưa khởi tạo được xác thực GitHub.')
        inFlight.current = false
        setGithubBusy(false)
      }
    }
  }
  async function unlinkGithubAccount() {
    if (inFlight.current || githubBusy || !user.github_login) return
    setGithubBusy(true); inFlight.current = true; setError(''); setMessage('')
    try {
      const updated = await accountApi.unlinkGithub()
      if (active.current) {
        accept(updated)
        setGithubDraft('')
        setMessage('Đã gỡ liên kết tài khoản GitHub.')
      }
    } catch (cause) {
      if (active.current) setError(cause instanceof Error ? cause.message : 'Chưa gỡ được liên kết GitHub.')
    } finally {
      inFlight.current = false
      if (active.current) setGithubBusy(false)
    }
  }
  async function acceptInvite(invite: PendingInvite) {
    if (inviteBusyId) return
    setInviteBusyId(invite.id); setError(''); setMessage('')
    try {
      const res = await productRequest<InviteAcceptResult>('/invites/accept', 'POST', { invite_id: invite.id })
      setInvites(old => old.filter(item => item.id !== invite.id))
      notifyRefresh()
      navigate(`/app/projects/${res.project_id}?section=updates`)
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Chưa chấp nhận được lời mời.')
    } finally {
      setInviteBusyId('')
    }
  }
  async function submit(event: FormEvent<HTMLFormElement>, mode: 'profile' | 'github' | 'password') {
    event.preventDefault()
    if (inFlight.current) return
    const form = event.currentTarget
    const data = new FormData(form)
    if (mode === 'password') {
      const nextPassword = String(data.get('password') ?? '')
      if (!isStrongPassword(nextPassword)) {
        setError('Mật khẩu cần tối thiểu 8 ký tự và có đủ chữ hoa, chữ thường, chữ số và ký tự đặc biệt.')
        return
      }
      if (nextPassword !== String(data.get('confirm') ?? '')) {
        setError('Hai mật khẩu chưa khớp.')
        return
      }
    }
    setBusy(true); inFlight.current = true; setError(''); setMessage('')
    try {
      if (mode === 'password') {
        const result = await accountApi.change({ current_password: String(data.get('current_password')), password: String(data.get('password')) })
        if (!active.current) return
        form.reset(); clear(); navigate('/login', { replace: true, state: { message: result.message } })
      } else if (mode === 'profile') {
        const updated = await accountApi.profile({
          display_name: String(data.get('display_name')),
          github_profile: user.github_login ?? '',
        })
        if (active.current) {
          accept(updated)
          setMessage('Đã cập nhật hồ sơ cá nhân.')
        }
      } else {
        const rawGithub = (githubDraft ?? user.github_login ?? '').trim()
        const updated = await accountApi.profile({
          display_name: user.display_name,
          github_profile: rawGithub,
        })
        if (active.current) {
          accept(updated)
          setGithubDraft(null)
          setMessage(updated.github_login ? `Đã liên kết GitHub @${updated.github_login}.` : 'Đã cập nhật liên kết GitHub.')
        }
      }
    } catch (cause) { if (active.current) setError(cause instanceof Error ? cause.message : 'Chưa cập nhật được.') }
    finally { inFlight.current = false; if (active.current) setBusy(false) }
  }

  const githubInputValue = githubDraft ?? user.github_login ?? ''
  const supportCode = `SR-${user.id.replace(/-/g, '').slice(0, 6).toUpperCase()}`
  const tabs: readonly [AccountTab, string][] = [
    ['profile', 'Hồ sơ cá nhân'],
    ['password', 'Đổi mật khẩu'],
    ['connections', 'Tài khoản liên kết'],
    ['invites', 'Lời mời & thành viên'],
  ]

  return <section className="account-panel">
    <p className="eyebrow">KHÔNG GIAN CÁ NHÂN</p>
    <div className="account-header-row">
      <div className="account-identity-head">
        <span className="account-hero-avatar" aria-hidden="true">
          {user.github_avatar_url
            ? <img src={user.github_avatar_url} alt="" />
            : user.display_name.slice(0, 1).toUpperCase()}
        </span>
        <div>
          <h1>{user.display_name}</h1>
          <p className="account-subline">{user.email} <span className={`status-pill ${user.verified ? 'verified' : ''}`}>{user.verified ? 'Đã xác thực' : 'Chưa xác thực'}</span></p>
        </div>
      </div>
      <button
        type="button"
        className="secondary-action"
        onClick={() => {
          if (typeof navigator !== 'undefined' && navigator.clipboard) {
            void navigator.clipboard.writeText(supportCode).catch(() => {})
          }
          setCopiedId(true)
          window.setTimeout(() => setCopiedId(false), 1800)
        }}
      >
        {copiedId ? `Đã sao chép ${supportCode}` : `Mã hỗ trợ: ${supportCode}`}
      </button>
    </div>

    <nav className="project-status-tabs account-tabs" aria-label="Mục cài đặt tài khoản">
      {tabs.map(([id, label]) => (
        <button key={id} type="button" aria-pressed={activeTab === id} onClick={() => selectTab(id)}>
          {label}
        </button>
      ))}
    </nav>

    {!user.verified && <FormNotice>Hãy <Link to="/check-email">xác thực email</Link> trước khi sử dụng chức năng nghiệp vụ.</FormNotice>}
    {error && <FormNotice error>{error}</FormNotice>}
    {message && <FormNotice>{message}</FormNotice>}

    {activeTab === 'profile' && (
      <form className="account-form auth-card" onSubmit={event => void submit(event, 'profile')} aria-busy={busy}>
        <h2>Hồ sơ cá nhân</h2>
        <div className="field">
          <label htmlFor="display_name">Tên hiển thị</label>
          <input id="display_name" name="display_name" defaultValue={user.display_name} required maxLength={80} autoComplete="name" />
        </div>
        <div className="field">
          <label htmlFor="account_email">Email đăng nhập</label>
          <input id="account_email" value={user.email} readOnly disabled />
        </div>
        <button type="submit" className="primary-button" disabled={busy}>{busy ? 'Đang lưu…' : 'Lưu hồ sơ'}</button>
      </form>
    )}

    {activeTab === 'password' && (
      user.verified ? (
        <form className="account-form auth-card" onSubmit={event => void submit(event, 'password')} aria-busy={busy}>
          <h2>Đổi mật khẩu</h2>
          <PasswordField name="current_password" label="Mật khẩu hiện tại" current />
          <PasswordField label="Mật khẩu mới" />
          <PasswordField name="confirm" label="Nhập lại mật khẩu mới" confirm />
          <p className="muted">Sau khi đổi mật khẩu, tất cả phiên đăng nhập hiện tại sẽ bị thu hồi để đảm bảo an toàn.</p>
          <button type="submit" className="primary-button" disabled={busy}>{busy ? 'Đang cập nhật…' : 'Cập nhật mật khẩu'}</button>
        </form>
      ) : (
        <div className="auth-card"><p>Hãy xác thực email trước khi đổi mật khẩu.</p></div>
      )
    )}

    {activeTab === 'connections' && (
      <div className="account-connections-grid">
        <form className="account-form auth-card" onSubmit={event => void submit(event, 'github')} aria-busy={busy || githubBusy}>
          <div className="account-conn-head">
            <div className="account-conn-title">
              <GithubGlyph />
              <div>
                <h2>Tài khoản GitHub</h2>
                <p className="muted">Xác thực trực tiếp để đăng nhập nhanh và tự động gán tác giả commit trong nhóm.</p>
              </div>
            </div>
            {user.github_login && (
              <span className={`status-pill ${user.github_verified ? 'verified' : ''}`}>
                {user.github_verified ? `@${user.github_login} · Đã xác thực OAuth` : `@${user.github_login}`}
              </span>
            )}
          </div>
          {!user.github_verified && (
            <div className="field">
              <label htmlFor="github_profile">Username hoặc link GitHub (nhập tay)</label>
              <input id="github_profile" name="github_profile" value={githubInputValue} onChange={event => setGithubDraft(event.target.value)} maxLength={200} placeholder="https://github.com/username hoặc username" autoComplete="off" spellCheck={false} />
            </div>
          )}
          <div className="account-conn-actions">
            {!user.github_verified && (
              <>
                <button type="button" className="primary-button" disabled={busy || githubBusy} onClick={() => void startGithubVerify()}>
                  {githubBusy ? 'Đang chuyển tới GitHub…' : 'Liên kết & xác thực GitHub'}
                </button>
                <button type="submit" disabled={busy || githubBusy}>Lưu username</button>
              </>
            )}
            {user.github_login && (
              <button type="button" className="project-danger" disabled={busy || githubBusy} onClick={() => void unlinkGithubAccount()}>
                Gỡ liên kết
              </button>
            )}
          </div>
        </form>

        <div className="auth-card account-conn-card">
          <div className="account-conn-head">
            <div className="account-conn-title">
              <GoogleGlyph />
              <div>
                <h2>Tài khoản Google</h2>
                <p className="muted">Dùng chung địa chỉ email <strong>{user.email}</strong> để đăng nhập nhanh một chạm từ màn hình đăng nhập khi máy chủ đã cấu hình Google OAuth.</p>
              </div>
            </div>
            <span className="status-pill verified">Email khớp</span>
          </div>
        </div>
      </div>
    )}

    {activeTab === 'invites' && (
      <div className="auth-card account-invites-card">
        <div className="account-conn-head">
          <div>
            <h2>Lời mời tham gia dự án</h2>
            <p className="muted">Các lời mời cộng tác gửi tới email {user.email} sẽ xuất hiện tại đây.</p>
          </div>
          <Link className="primary-button" to="/app/members">Mở quản lý thành viên →</Link>
        </div>
        {!invitesLoaded ? (
          <p role="status">Đang tải danh sách lời mời…</p>
        ) : invites.length === 0 ? (
          <p className="muted">Hiện không có lời mời nào đang chờ xác nhận.</p>
        ) : (
          <ul className="account-invite-list">
            {invites.map(inv => (
              <li key={inv.id} className="account-invite-row">
                <div>
                  <strong>{inv.project_title}</strong>
                  <small>Mời bởi {inv.owner_display_name} · Hết hạn {new Date(inv.expires_at).toLocaleDateString('vi-VN')}</small>
                </div>
                <button type="button" className="primary-button" disabled={inviteBusyId === inv.id} onClick={() => void acceptInvite(inv)}>
                  {inviteBusyId === inv.id ? 'Đang tham gia…' : 'Chấp nhận'}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    )}
  </section>
}
