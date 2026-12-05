import { Suspense, lazy, useEffect, useRef, useState } from 'react'
import { BrowserRouter, Link, NavLink, Navigate, Outlet, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { AuthProvider } from '../features/auth/AuthProvider'
import { accountApi, productRequest } from '../features/auth/authClient'
import { useAuth } from '../features/auth/authContext'
import { AccountView, AuthForm, FormNotice, SessionGate } from '../features/auth/AuthViews'
import { ConfirmDialog } from '../components/ConfirmDialog'
import { Dashboard } from '../features/projects/Dashboard'
import { WorkspaceIcon } from '../components/WorkspaceIcon'
import { BrandLogo } from '../components/BrandLogo'
import { ThemeToggle } from '../components/ThemeToggle'
import { ThemeController } from './theme'
import { InviteAcceptPage, NotificationBell } from '../features/projects/NotificationBell'
import { HomePage } from '../features/home/HomePage'
import type { components } from '../types/generated'

const LocalDemo = lazy(() => import('./App').then(m => ({ default: m.App })))
const Projects = lazy(() => import('../features/projects/Projects').then(m => ({ default: m.Projects })))
const ProjectDetail = lazy(() => import('../features/projects/Projects').then(m => ({ default: m.ProjectDetail })))
const RunDetail = lazy(() => import('../features/projects/Runs').then(m => ({ default: m.RunDetail })))
const Explorer = lazy(() => import('../features/explorer/Explorer').then(m => ({ default: m.Explorer })))
const WhatIf = lazy(() => import('../features/explorer/Scenarios').then(m => ({ default: m.WhatIf })))
const SavedScenario = lazy(() => import('../features/explorer/Scenarios').then(m => ({ default: m.SavedScenario })))
const SavedReports = lazy(() => import('../features/reports/SavedReports').then(m => ({ default: m.SavedReports })))

type ProjectSummary = components['schemas']['Project']
type ProjectPage = components['schemas']['ProjectPage']

const SIDEBAR_STORAGE_KEY = 'sr.sidebar.collapsed'
const LAST_PROJECT_STORAGE_KEY = 'sr.last.project'

function readStorage(key: string): string | null {
  try { return window.localStorage.getItem(key) } catch { return null }
}

function writeStorage(key: string, value: string) {
  try { window.localStorage.setItem(key, value) } catch { /* ignore private mode */ }
}

function NavigationFocus() {
  const { pathname } = useLocation()
  useEffect(() => {
    document.title = pathname === '/'
      ? 'SmartRegression AI — Phân tích ảnh hưởng & kiểm thử hồi quy'
      : 'SmartRegression AI · Không gian cá nhân'
    const heading = document.querySelector<HTMLElement>('h1')
    heading?.setAttribute('tabindex', '-1')
    heading?.focus({ preventScroll: true })
  }, [pathname])
  return null
}

function ProjectSettingsHub() {
  const navigate = useNavigate()
  const [projects, setProjects] = useState<ProjectSummary[] | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false
    productRequest<ProjectPage>('/projects?archived=false&deleted=false')
      .then(page => {
        if (cancelled) return
        const owned = page.items.filter(item => item.access_role !== 'member')
        const target = owned[0] ?? page.items[0]
        if (target) {
          navigate(`/app/projects/${target.id}?section=settings`, { replace: true })
          return
        }
        setProjects(page.items)
      })
      .catch(cause => { if (!cancelled) setError(cause instanceof Error ? cause.message : 'Chưa tải được danh sách dự án.') })
    return () => { cancelled = true }
  }, [navigate])

  if (error) return <section className="projects-page"><h1>Cài đặt dự án</h1><FormNotice error>{error}</FormNotice><Link className="secondary-action" to="/app/projects">Mở danh sách dự án</Link></section>
  if (projects === null) return <section className="projects-page"><h1>Cài đặt dự án</h1><p role="status">Đang mở cài đặt dự án…</p></section>
  return <section className="projects-page">
    <p className="eyebrow">CÀI ĐẶT DỰ ÁN</p>
    <h1>Cài đặt dự án</h1>
    <div className="auth-card empty-workspace">
      <h2>Chưa có dự án để cấu hình</h2>
      <p>Hãy tạo một dự án trước để quản lý thông tin repository, theo dõi tự động và vòng đời dự án.</p>
      <Link className="primary-button" to="/app/projects?create=1">+ Tạo dự án mới</Link>
    </div>
  </section>
}

function ProjectMembersHub() {
  const navigate = useNavigate()
  const [projects, setProjects] = useState<ProjectSummary[] | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false
    productRequest<ProjectPage>('/projects?archived=false&deleted=false')
      .then(page => {
        if (cancelled) return
        const owned = page.items.filter(item => item.access_role !== 'member')
        const target = owned[0] ?? page.items[0]
        if (target) {
          navigate(`/app/projects/${target.id}?section=members`, { replace: true })
          return
        }
        setProjects(page.items)
      })
      .catch(cause => { if (!cancelled) setError(cause instanceof Error ? cause.message : 'Chưa tải được danh sách dự án.') })
    return () => { cancelled = true }
  }, [navigate])

  if (error) return <section className="projects-page"><h1>Thành viên dự án</h1><FormNotice error>{error}</FormNotice><Link className="secondary-action" to="/app/projects">Mở danh sách dự án</Link></section>
  if (projects === null) return <section className="projects-page"><h1>Thành viên dự án</h1><p role="status">Đang mở quản lý thành viên…</p></section>
  return <section className="projects-page">
    <p className="eyebrow">CỘNG TÁC NHÓM</p>
    <h1>Thêm thành viên</h1>
    <div className="auth-card empty-workspace">
      <h2>Chưa có dự án để mời thành viên</h2>
      <p>Hãy tạo một dự án trước, sau đó mời đồng đội tham gia và phân vùng theo dõi mã nguồn.</p>
      <Link className="primary-button" to="/app/projects?create=1">+ Tạo dự án mới</Link>
    </div>
  </section>
}

function Shell() {
  const { state, clear } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [confirmLogout, setConfirmLogout] = useState(false)
  const [navigationOpen, setNavigationOpen] = useState(false)
  const [sidebarCollapsed, setSidebarCollapsed] = useState(() => readStorage(SIDEBAR_STORAGE_KEY) === '1')
  const [activeProjectMeta, setActiveProjectMeta] = useState<{ id: string; title: string; repo: string } | null>(null)
  const [switcherRoute, setSwitcherRoute] = useState<string | null>(null)
  const [switcherProjects, setSwitcherProjects] = useState<ProjectSummary[] | null>(null)
  const [switcherLoading, setSwitcherLoading] = useState(false)
  const [accountMenuOpen, setAccountMenuOpen] = useState(false)
  const [copiedCode, setCopiedCode] = useState(false)
  const switcherRef = useRef<HTMLDivElement | null>(null)
  const accountMenuRef = useRef<HTMLDivElement | null>(null)
  const inFlight = useRef(false)

  const routeKey = `${location.pathname}${location.search}`
  const switcherOpen = switcherRoute === routeKey
  const projectMatch = location.pathname.match(/^\/app\/projects\/([^/]+)/)
  const activeProjectId = projectMatch?.[1] ?? null
  const isProjectSettings = activeProjectId !== null && new URLSearchParams(location.search).get('section') === 'settings'
  const settingsActive = isProjectSettings || location.pathname === '/app/settings'

  useEffect(() => {
    if (activeProjectId) writeStorage(LAST_PROJECT_STORAGE_KEY, activeProjectId)
  }, [activeProjectId])

  useEffect(() => {
    const onProjectLoaded = (event: Event) => {
      const detail = (event as CustomEvent<{ id: string; title: string; repo: string }>).detail
      if (detail?.id) setActiveProjectMeta(detail)
    }
    window.addEventListener('sr:project-loaded', onProjectLoaded)
    return () => window.removeEventListener('sr:project-loaded', onProjectLoaded)
  }, [])

  useEffect(() => {
    if (!navigationOpen) return
    const close = (event: KeyboardEvent) => { if (event.key === 'Escape') setNavigationOpen(false) }
    window.addEventListener('keydown', close)
    return () => window.removeEventListener('keydown', close)
  }, [navigationOpen])

  useEffect(() => {
    if (!switcherOpen) return
    const onKeyDown = (event: KeyboardEvent) => { if (event.key === 'Escape') setSwitcherRoute(null) }
    const onPointerDown = (event: MouseEvent) => {
      if (switcherRef.current && !switcherRef.current.contains(event.target as Node)) setSwitcherRoute(null)
    }
    window.addEventListener('keydown', onKeyDown)
    window.addEventListener('mousedown', onPointerDown)
    return () => {
      window.removeEventListener('keydown', onKeyDown)
      window.removeEventListener('mousedown', onPointerDown)
    }
  }, [switcherOpen])

  useEffect(() => {
    if (!accountMenuOpen) return
    const onKeyDown = (event: KeyboardEvent) => { if (event.key === 'Escape') setAccountMenuOpen(false) }
    const onPointerDown = (event: MouseEvent) => {
      if (accountMenuRef.current && !accountMenuRef.current.contains(event.target as Node)) setAccountMenuOpen(false)
    }
    window.addEventListener('keydown', onKeyDown)
    window.addEventListener('mousedown', onPointerDown)
    return () => {
      window.removeEventListener('keydown', onKeyDown)
      window.removeEventListener('mousedown', onPointerDown)
    }
  }, [accountMenuOpen])

  function toggleSidebarCollapse() {
    setSidebarCollapsed(value => {
      const next = !value
      writeStorage(SIDEBAR_STORAGE_KEY, next ? '1' : '0')
      return next
    })
  }

  async function toggleSwitcher() {
    const next = !switcherOpen
    setSwitcherRoute(next ? routeKey : null)
    if (!next || switcherLoading || !user) return
    setSwitcherLoading(true)
    try {
      const page = await productRequest<ProjectPage>('/projects?archived=false&deleted=false')
      setSwitcherProjects(page.items)
    } catch {
      setSwitcherProjects(old => old ?? [])
    } finally {
      setSwitcherLoading(false)
    }
  }

  const user = state.kind === 'user' ? state.user : null
  async function logout() {
    if (inFlight.current) return
    inFlight.current = true; setBusy(true); setError('')
    try {
      await accountApi.logout()
      try { window.localStorage.removeItem(LAST_PROJECT_STORAGE_KEY) } catch { /* ignore */ }
      setActiveProjectMeta(null); setSwitcherProjects(null); setSwitcherRoute(null)
      clear(); navigate('/login', { replace: true })
    }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Đăng xuất chưa hoàn tất.') }
    finally { inFlight.current = false; setBusy(false) }
  }
  const savedProjectId = user ? readStorage(LAST_PROJECT_STORAGE_KEY) : null
  const settingsTarget = activeProjectId
    ? `/app/projects/${activeProjectId}?section=settings`
    : savedProjectId
      ? `/app/projects/${savedProjectId}?section=settings`
      : '/app/settings'

  const currentProjectLabel = activeProjectMeta?.id === activeProjectId
    ? activeProjectMeta.repo || activeProjectMeta.title
    : 'Dự án'

  const sectionTitle = location.pathname === '/reports'
    ? 'Báo cáo đã lưu'
    : location.pathname.includes('/invites')
      ? 'Lời mời dự án'
      : location.pathname.includes('/trash')
        ? 'Thùng rác'
        : location.pathname === '/app/settings' || isProjectSettings
          ? 'Cài đặt'
          : location.pathname.includes('/projects')
            ? 'Dự án'
            : location.pathname.includes('/account')
              ? 'Tài khoản'
              : 'Tổng quan'

  return <div className={`workspace-shell${navigationOpen ? ' navigation-open' : ''}${sidebarCollapsed ? ' sidebar-collapsed' : ''}`}><aside id="workspace-navigation" className="workspace-sidebar">
    <div className="sidebar-top">
      <Link className="brand" to="/" title="SmartRegression — Về trang chủ"><span className="brand-mark brand-mark-svg"><BrandLogo size={36} /></span><span className="brand-text">SmartRegression<small>Phân tích mã nguồn</small></span></Link>
    </div>
    <nav aria-label="Điều hướng chính" onClick={() => setNavigationOpen(false)}>
      <NavLink to="/app" end title="Tổng quan"><WorkspaceIcon name="overview" /><span className="nav-label">Tổng quan</span></NavLink>
      <NavLink to="/app/projects" title="Dự án" className={({ isActive }) => isActive && !isProjectSettings ? 'active' : undefined}><WorkspaceIcon name="projects" /><span className="nav-label">Dự án</span></NavLink>
      <NavLink to="/app/trash" title="Thùng rác"><WorkspaceIcon name="trash" /><span className="nav-label">Thùng rác</span></NavLink>
      <Link to={settingsTarget} title="Cài đặt" className={settingsActive ? 'active' : undefined}><WorkspaceIcon name="settings" /><span className="nav-label">Cài đặt</span></Link>
    </nav><div className="sidebar-footer">{user ? (() => {
      const supportCode = `SR-${user.id.replace(/-/g, '').slice(0, 6).toUpperCase()}`
      const goAccountTab = (tab: string) => {
        setAccountMenuOpen(false)
        setNavigationOpen(false)
        navigate(`/app/account?tab=${tab}`)
      }
      const copySupportCode = () => {
        if (typeof navigator !== 'undefined' && navigator.clipboard) {
          void navigator.clipboard.writeText(supportCode).catch(() => {})
        }
        setCopiedCode(true)
        window.setTimeout(() => setCopiedCode(false), 1800)
      }
      return <div className="sidebar-account-wrap" ref={accountMenuRef}>
        {accountMenuOpen && (
          <div className="sidebar-account-popover" role="menu" aria-label="Menu tài khoản">
            <div className="sidebar-account-popover-head">
              <span className="avatar avatar-lg" aria-hidden="true">
                {user.github_avatar_url
                  ? <img src={user.github_avatar_url} alt="" />
                  : user.display_name.slice(0, 1).toUpperCase()}
              </span>
              <div className="sidebar-account-popover-id">
                <strong>{user.display_name}</strong>
                <small>{user.github_login ? `@${user.github_login}` : user.email}</small>
              </div>
            </div>
            <div className="sidebar-account-popover-group">
              <button type="button" role="menuitem" className="sidebar-account-item" onClick={() => goAccountTab('profile')}>
                <WorkspaceIcon name="account" />
                <span>Hồ sơ cá nhân</span>
              </button>
              <button type="button" role="menuitem" className="sidebar-account-item" onClick={() => goAccountTab('password')}>
                <WorkspaceIcon name="key" />
                <span>Đổi mật khẩu</span>
              </button>
              <button type="button" role="menuitem" className="sidebar-account-item" onClick={() => goAccountTab('connections')}>
                <WorkspaceIcon name="link" />
                <span>Tài khoản liên kết</span>
                {user.github_verified && <span className="sidebar-account-badge">GitHub ✓</span>}
              </button>
              <button type="button" role="menuitem" className="sidebar-account-item" onClick={() => goAccountTab('invites')}>
                <WorkspaceIcon name="users" />
                <span>Lời mời &amp; thành viên</span>
              </button>
              <button type="button" role="menuitem" className="sidebar-account-item" onClick={copySupportCode}>
                <WorkspaceIcon name={copiedCode ? 'check' : 'copy'} />
                <span>{copiedCode ? `Đã sao chép ${supportCode}` : `Sao chép mã ${supportCode}`}</span>
              </button>
            </div>
            <div className="sidebar-account-popover-foot">
              <button type="button" role="menuitem" className="sidebar-account-item is-danger" disabled={busy} onClick={() => { setAccountMenuOpen(false); setConfirmLogout(true) }}>
                <WorkspaceIcon name="logout" />
                <span>{busy ? 'Đang đăng xuất…' : 'Đăng xuất'}</span>
              </button>
            </div>
          </div>
        )}
        <button
          type="button"
          className={`sidebar-person sidebar-person-trigger${accountMenuOpen || location.pathname.includes('/account') ? ' active' : ''}`}
          aria-haspopup="menu"
          aria-expanded={accountMenuOpen}
          title={`${user.display_name} (${user.email})`}
          onClick={() => setAccountMenuOpen(open => !open)}
        >
          <span className="avatar" aria-hidden="true">
            {user.github_avatar_url
              ? <img src={user.github_avatar_url} alt="" />
              : user.display_name.slice(0, 1).toUpperCase()}
          </span>
          <div className="sidebar-person-meta">
            <strong>{user.display_name}</strong>
            <small>{user.github_login ? `@${user.github_login}` : user.email}</small>
          </div>
          <span className="sidebar-person-chevron" aria-hidden="true"><WorkspaceIcon name="chevronsUpDown" /></span>
        </button>
      </div>
    })() : <><p className="sidebar-guest-note">Đọc báo cáo trên máy mà không cần đăng nhập.</p><Link className="secondary-action" to="/login">Đăng nhập</Link></>}</div>
  </aside><div className="workspace-content"><header className="workspace-header"><div className="workspace-breadcrumb">
      <button type="button" className="navigation-toggle" aria-label={navigationOpen ? 'Đóng điều hướng' : 'Mở điều hướng'} aria-controls="workspace-navigation" aria-expanded={navigationOpen} onClick={() => setNavigationOpen(value => !value)}><WorkspaceIcon name={navigationOpen ? 'close' : 'menu'} /></button>
      <button type="button" className="sidebar-header-toggle" aria-label={sidebarCollapsed ? 'Mở rộng thanh bên' : 'Thu gọn thanh bên'} title={sidebarCollapsed ? 'Mở rộng thanh bên' : 'Thu gọn thanh bên'} aria-expanded={!sidebarCollapsed} onClick={toggleSidebarCollapse}><WorkspaceIcon name="sidebar" /></button>
      <Link className="breadcrumb-root" to="/app">Không gian cá nhân</Link>
      <span aria-hidden="true">/</span>
      {activeProjectId ? <>
        <div className="project-switcher" ref={switcherRef}>
          <button type="button" className="project-switcher-trigger" aria-haspopup="menu" aria-expanded={switcherOpen} onClick={() => void toggleSwitcher()}>
            <span className="project-switcher-label">{currentProjectLabel}</span>
            <WorkspaceIcon name="chevronDown" />
          </button>
          {switcherOpen && <div className="project-switcher-menu" role="menu" aria-label="Chuyển nhanh dự án">
            <span className="project-switcher-heading">Chuyển nhanh dự án</span>
            {switcherLoading && !switcherProjects && <p className="project-switcher-empty">Đang tải dự án…</p>}
            {switcherProjects && switcherProjects.length === 0 && <p className="project-switcher-empty">Chưa có dự án nào.</p>}
            {switcherProjects?.map(item => <button type="button" role="menuitem" key={item.id} className={`project-switcher-item${item.id === activeProjectId ? ' is-current' : ''}`} onClick={() => { setSwitcherRoute(null); navigate(isProjectSettings ? `/app/projects/${item.id}?section=settings` : `/app/projects/${item.id}`) }}>
              <span><strong>{item.title}</strong><small>{item.repository_url.replace('https://github.com/', '')}</small></span>
              {item.id === activeProjectId && <span className="project-switcher-check" aria-hidden="true">✓</span>}
            </button>)}
            <Link className="project-switcher-all" to="/app/projects" onClick={() => setSwitcherRoute(null)}>← Tất cả dự án</Link>
          </div>}
        </div>
        {isProjectSettings && <><span aria-hidden="true">/</span><strong>Cài đặt</strong></>}
      </> : <strong>{sectionTitle}</strong>}
    </div>
    <div className="workspace-header-actions">{user?.verified && <NotificationBell />}<ThemeToggle /><span className="status-pill"><span className="status-dot" />{user ? user.verified ? 'Email đã xác thực' : 'Chờ xác thực email' : 'Chế độ đọc file'}</span></div></header>
    <main id="main-content" className="workspace-main">{error && <FormNotice error>{error}</FormNotice>}<div className="route-content" key={location.pathname}><Outlet /></div></main></div>
    <ConfirmDialog open={confirmLogout} title="Đăng xuất khỏi tài khoản?" confirmLabel="Đăng xuất" appearance="signout"
      onClose={() => setConfirmLogout(false)} onConfirm={() => { setConfirmLogout(false); void logout() }}>
      Bạn sẽ trở về trang đăng nhập. Chỉ phiên đăng nhập này kết thúc; bạn có thể quay lại bất cứ lúc nào.
    </ConfirmDialog></div>
}

function Home() {
  return <Dashboard />
}

function Profile() {
  const { state } = useAuth()
  return state.kind === 'user' ? <AccountView key={state.user.id} user={state.user} /> : null
}

function DemoRoute({ local }: { local: boolean | null }) {
  if (local === null) return <FormNotice>Đang kiểm tra chế độ demo…</FormNotice>
  if (!local) return <Navigate to="/login" replace />
  return <><nav className="demo-return"><Link to="/login">← Tài khoản SmartRegression</Link><span>DEMO LOCAL · không phải dữ liệu tài khoản</span></nav><LocalDemo /></>
}

export function ApplicationRoutes({ local }: { local: boolean | null }) {
  return <><a className="skip-link" href="#main-content">Bỏ qua đến nội dung</a><NavigationFocus /><Suspense fallback={<main id="main-content" className="workspace-main"><p role="status">Đang tải trang…</p></main>}><Routes>
    <Route path="/" element={<HomePage />} />
    <Route path="/login" element={<AuthForm key="login" kind="login" />} />
    <Route path="/register" element={<AuthForm key="register" kind="register" />} />
    <Route path="/forgot-password" element={<AuthForm key="forgot" kind="forgot" />} />
    <Route path="/verify-email" element={<AuthForm key="verify" kind="verify" />} />
    <Route path="/reset-password" element={<AuthForm key="reset" kind="reset" />} />
    <Route path="/check-email" element={<AuthForm key="check" kind="check" />} />
    <Route element={<Shell />}><Route path="/reports" element={<SavedReports />} /></Route>
    <Route element={<SessionGate />}><Route path="/app" element={<Shell />}>
      <Route element={<SessionGate verified />}><Route index element={<Home />} />
        <Route path="projects" element={<Projects key="projects" mode="projects" />} />
        <Route path="trash" element={<Projects key="trash" mode="trash" />} />
        <Route path="projects/:projectId" element={<ProjectDetail />} />
        <Route path="projects/:projectId/runs/:runId" element={<RunDetail />} />
        <Route path="projects/:projectId/explorer" element={<Explorer />} />
        <Route path="projects/:projectId/what-if" element={<WhatIf />} />
        <Route path="projects/:projectId/scenarios/:scenarioId" element={<SavedScenario />} />
        <Route path="settings" element={<ProjectSettingsHub />} />
        <Route path="members" element={<ProjectMembersHub />} />
        <Route path="invites/accept" element={<InviteAcceptPage />} />
      </Route>
      <Route path="account" element={<Profile />} />
    </Route></Route>
    <Route path="/demo" element={<DemoRoute local={local} />} />
    <Route path="*" element={<main id="main-content"><h1>Không tìm thấy trang</h1><Link to="/">Về trang chính</Link></main>} />
  </Routes></Suspense>{local && <Link className="local-demo-link" to="/demo">Mở demo local / báo cáo offline</Link>}</>
}

export function Application() {
  const [local, setLocal] = useState<boolean | null>(null)
  useEffect(() => {
    const controller = new AbortController()
    fetch('/api/v1/capabilities', { signal: controller.signal, cache: 'no-store' })
      .then(response => { if (!response.ok) throw new Error('Capabilities unavailable'); return response.json() })
      .then((data: unknown) => { if (!controller.signal.aborted) setLocal(typeof data === 'object' && data !== null && 'local_demo' in data && data.local_demo === true) })
      .catch(() => { if (!controller.signal.aborted) setLocal(import.meta.env.DEV && ['localhost', '127.0.0.1'].includes(window.location.hostname)) })
    return () => controller.abort()
  }, [])
  return <><ThemeController /><BrowserRouter><AuthProvider><ApplicationRoutes local={local} /></AuthProvider></BrowserRouter></>
}
