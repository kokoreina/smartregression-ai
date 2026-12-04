import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { BrandLogo } from '../../components/BrandLogo'
import { ThemeToggle } from '../../components/ThemeToggle'
import { useAuth } from '../auth/authContext'
import './homePage.css'

const STEP_DURATION_MS = 5500

const STEPS = [
  {
    index: 0,
    num: '01',
    title: 'Kiến trúc',
    sub: 'sơ đồ dịch vụ tự động từ mã nguồn AST',
    caption: '01 · Kiến trúc tổng thể dự án (AST)',
    dropdownDesc: 'Tự động dựng sơ đồ tầng dịch vụ & cạnh phụ thuộc có bằng chứng dòng code',
  },
  {
    index: 1,
    num: '02',
    title: 'Ưu tiên',
    sub: 'lọc bỏ nhiễu, chỉ giữ tác động thật',
    caption: '02 · Lọc ưu tiên & giảm nhiễu Hub',
    dropdownDesc: 'Phân loại rủi ro theo symbol AST, tự động thu gọn các file không chạm hàm sửa',
  },
  {
    index: 2,
    num: '03',
    title: 'Hiểu rõ',
    sub: 'ảnh hưởng từng commit',
    caption: '03 · Hiểu rõ ảnh hưởng từng commit',
    dropdownDesc: 'Truy vết trực tiếp, chuỗi nhiều bước & giải thích AI dùng chung đã lưu',
  },
  {
    index: 3,
    num: '04',
    title: 'Cảnh báo',
    sub: 'đúng người phụ trách & xác nhận 2 chiều',
    caption: '04 · Cảnh báo chéo & xác nhận 2 chiều',
    dropdownDesc: 'Chỉ báo người phụ trách vùng bị chạm mức Cao/Trung bình, không spam cả nhóm',
  },
  {
    index: 4,
    num: '05',
    title: 'Kiểm thử',
    sub: 'chọn đúng regression test cần chạy',
    caption: '05 · Kiểm thử hồi quy ưu tiên',
    dropdownDesc: 'Chọn lọc tập file test liên quan trực tiếp để chạy lại nhanh hơn',
  },
] as const

const SAMPLE_PYTEST_CMD = 'pytest backend/tests/unit/test_architecture_system.py backend/tests/unit/test_architecture_v2.py'

function prefersReducedMotion(): boolean {
  return typeof window !== 'undefined' && typeof window.matchMedia === 'function'
    && window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

export function HomePage() {
  const { state } = useAuth()
  const signedIn = state.kind === 'user'
  const workspaceHref = signedIn ? (state.user.verified ? '/app' : '/check-email') : '/login'
  const projectsHref = signedIn ? '/app/projects' : '/login'
  const membersHref = signedIn ? '/app/members' : '/login'

  const [activeIndex, setActiveIndex] = useState(2)
  const [autoPlay, setAutoPlay] = useState(() => !prefersReducedMotion())
  const [cycle, setCycle] = useState(0)
  const [dropdownOpen, setDropdownOpen] = useState(false)
  const [copiedCmd, setCopiedCmd] = useState(false)

  const dropdownRef = useRef<HTMLDivElement | null>(null)
  const showcaseRef = useRef<HTMLElement | null>(null)

  useEffect(() => {
    if (!autoPlay) return
    const timer = window.setInterval(() => {
      setActiveIndex(prev => (prev + 1) % STEPS.length)
      setCycle(prev => prev + 1)
    }, STEP_DURATION_MS)
    return () => window.clearInterval(timer)
  }, [autoPlay, cycle])

  useEffect(() => {
    if (!dropdownOpen) return
    const onPointer = (event: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setDropdownOpen(false)
      }
    }
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setDropdownOpen(false)
    }
    document.addEventListener('click', onPointer)
    window.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('click', onPointer)
      window.removeEventListener('keydown', onKey)
    }
  }, [dropdownOpen])

  function selectPanel(index: number, scroll = false) {
    setActiveIndex(index)
    setCycle(prev => prev + 1)
    setDropdownOpen(false)
    if (scroll) {
      showcaseRef.current?.scrollIntoView({ behavior: prefersReducedMotion() ? 'auto' : 'smooth', block: 'nearest' })
    }
  }

  function copySampleCommand() {
    if (typeof navigator !== 'undefined' && navigator.clipboard) {
      void navigator.clipboard.writeText(SAMPLE_PYTEST_CMD).catch(() => {})
    }
    setCopiedCmd(true)
    window.setTimeout(() => setCopiedCmd(false), 1800)
  }

  const currentStep = STEPS[activeIndex] ?? STEPS[2]

  return (
    <div className="sr-home">
      <header className="sr-home-navbar">
        <div className="sr-home-navbar-inner">
          <Link to="/" className="sr-home-brand" aria-label="SmartRegression AI — Trang chủ">
            <BrandLogo size={36} />
            <span>SmartRegression</span>
            <span className="sr-home-brand-badge">AI</span>
          </Link>

          <nav className="sr-home-nav" aria-label="Chức năng chính">
            <div className="sr-home-dropdown-wrap" ref={dropdownRef}>
              <button
                type="button"
                className={`sr-home-nav-item${dropdownOpen ? ' is-open' : ''}`}
                aria-haspopup="menu"
                aria-expanded={dropdownOpen}
                onClick={() => setDropdownOpen(open => !open)}
              >
                <span>Khám phá</span>
                <span aria-hidden="true">▾</span>
              </button>
              {dropdownOpen && (
                <div className="sr-home-dropdown-menu" role="menu" aria-label="Các bước phân tích">
                  {STEPS.map(step => (
                    <button
                      key={step.index}
                      type="button"
                      role="menuitem"
                      className="sr-home-dropdown-item"
                      onClick={() => selectPanel(step.index, true)}
                    >
                      <strong>{step.caption}</strong>
                      <small>{step.dropdownDesc}</small>
                    </button>
                  ))}
                </div>
              )}
            </div>

            <Link to={projectsHref} className="sr-home-nav-item">
              Dự án
            </Link>
            <button type="button" className="sr-home-nav-item" onClick={() => selectPanel(2, true)}>
              Thay đổi &amp; ảnh hưởng
            </button>
            <button type="button" className="sr-home-nav-item" onClick={() => selectPanel(3, true)}>
              <span>Nhật ký nhóm</span>
              <span className="sr-home-nav-dot" aria-hidden="true" />
            </button>
            <Link to={membersHref} className="sr-home-nav-item">
              Thêm thành viên
            </Link>
          </nav>

          <div className="sr-home-actions">
            <ThemeToggle />
            {signedIn ? (
              <Link to={workspaceHref} className="sr-home-btn-emerald">
                <span>Vào không gian làm việc</span>
                <span aria-hidden="true">→</span>
              </Link>
            ) : (
              <>
                <Link to="/login" className="sr-home-btn-ghost">
                  Đăng nhập
                </Link>
                <Link to="/register" className="sr-home-btn-cta">
                  <span>Bắt đầu ngay</span>
                  <span aria-hidden="true">→</span>
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main id="main-content" className="sr-home-main">
        <section className="sr-home-hero">
          <div className="sr-home-hero-copy">
            <span className="sr-home-eyebrow-pill">
              <span className="sr-home-nav-dot" aria-hidden="true" />
              Phân tích ảnh hưởng tĩnh AST · Cảnh báo 2 chiều · Giải thích AI tùy chọn
            </span>
            <h1>Hiểu rõ tác động từng commit trước khi regression xảy ra</h1>
          </div>
          <p className="sr-home-hero-note">
            Bấm vào từng cột <strong>01 → 05</strong> (minh họa luồng hoạt động) để xem cách SmartRegression truy vết bằng chứng code, báo đúng người phụ trách và chọn bộ test ưu tiên.
          </p>
        </section>

        <section ref={showcaseRef} aria-label="Trình diễn 5 bước hoạt động của SmartRegression AI">
          <div className="sr-accordion-frame">
            {/* PANEL 01: KIẾN TRÚC TỔNG THỂ */}
            <article className={`sr-acc-panel${activeIndex === 0 ? ' is-active' : ''}`}>
              <div className="sr-acc-progress">
                {activeIndex === 0 && (
                  <div
                    key={`p0-${cycle}`}
                    className={`sr-acc-progress-fill ${autoPlay ? 'is-running' : 'is-paused'}`}
                  />
                )}
              </div>
              <button
                type="button"
                className="sr-acc-head-btn"
                aria-expanded={activeIndex === 0}
                onClick={() => selectPanel(0)}
              >
                <span className="sr-acc-num">01</span>
                <span className="sr-acc-title">Kiến trúc</span>
                <span className="sr-acc-sub">sơ đồ dịch vụ tự động từ mã nguồn AST</span>
              </button>
              <div className="sr-acc-stage">
                <div className="sr-mini-win">
                  <div className="sr-mini-bar">
                    <div className="sr-mini-bar-left">
                      <span className="sr-win-pill is-emerald">Cây dịch vụ · AST</span>
                      <strong>Kiến trúc tổng thể dự án</strong>
                    </div>
                    <code>kokoreina/smartregression-ai</code>
                  </div>
                  <div className="sr-mini-body">
                    <div className="sr-anim-scan" aria-hidden="true" />
                    <svg viewBox="0 0 540 264" width="100%" height="100%" aria-label="Minh họa sơ đồ tầng kiến trúc SmartRegression">
                      {/* Animated emerald connectors */}
                      <path d="M134 62 L210 62" stroke="#34d399" strokeWidth="2" fill="none" className="sr-anim-dash" />
                      <path d="M330 62 L404 62" stroke="#34d399" strokeWidth="2" fill="none" className="sr-anim-dash" />
                      <path d="M270 94 L270 154" stroke="#10b981" strokeWidth="2" fill="none" className="sr-anim-dash" />
                      <path d="M134 186 L210 186" stroke="#64748b" strokeWidth="1.6" fill="none" className="sr-anim-dash" />
                      <path d="M330 186 L404 186" stroke="#fbbf24" strokeWidth="1.8" fill="none" className="sr-anim-dash" />

                      <rect x="16" y="30" width="118" height="64" rx="10" fill="#12212c" stroke="#294558" />
                      <text x="28" y="56" fill="#f8fafc" fontSize="12" fontWeight="700">Frontend UI</text>
                      <text x="28" y="75" fill="#94a3b8" fontSize="10" fontFamily="monospace">React · Vite</text>

                      <rect x="210" y="30" width="120" height="64" rx="10" fill="#0d2621" stroke="#34d399" strokeWidth="1.6" />
                      <text x="223" y="56" fill="#f8fafc" fontSize="12" fontWeight="700">API · FastAPI</text>
                      <text x="223" y="75" fill="#6ee7b7" fontSize="10" fontFamily="monospace">api/routes/*</text>

                      <rect x="404" y="30" width="118" height="64" rx="10" fill="#12212c" stroke="#294558" />
                      <text x="416" y="56" fill="#f8fafc" fontSize="12" fontWeight="700">AST Core</text>
                      <text x="416" y="75" fill="#94a3b8" fontSize="10" fontFamily="monospace">core/explorer</text>

                      <rect x="16" y="154" width="118" height="64" rx="10" fill="#12212c" stroke="#294558" />
                      <text x="28" y="180" fill="#f8fafc" fontSize="12" fontWeight="700">GitHub Repo</text>
                      <text x="28" y="199" fill="#94a3b8" fontSize="10" fontFamily="monospace">Commits · Tree</text>

                      <rect x="210" y="154" width="120" height="64" rx="10" fill="#0f231e" stroke="#10b981" strokeWidth="1.5" />
                      <text x="223" y="180" fill="#f8fafc" fontSize="12" fontWeight="700">PostgreSQL 17</text>
                      <text x="223" y="199" fill="#34d399" fontSize="10" fontFamily="monospace">Cache · Acks</text>

                      <rect x="404" y="154" width="118" height="64" rx="10" fill="#1d1a12" stroke="#d97706" />
                      <text x="416" y="180" fill="#f8fafc" fontSize="12" fontWeight="700">AI Opt-In</text>
                      <text x="416" y="199" fill="#fbbf24" fontSize="10" fontFamily="monospace">NVIDIA NIM</text>
                    </svg>
                    <div className="sr-mini-footer">
                      <span>Mọi khối &amp; kết nối gắn bằng chứng file thực tế</span>
                      <code>Chạy 100% không cần AI</code>
                    </div>
                  </div>
                </div>
              </div>
            </article>

            {/* PANEL 02: ƯU TIÊN */}
            <article className={`sr-acc-panel${activeIndex === 1 ? ' is-active' : ''}`}>
              <div className="sr-acc-progress">
                {activeIndex === 1 && (
                  <div
                    key={`p1-${cycle}`}
                    className={`sr-acc-progress-fill ${autoPlay ? 'is-running' : 'is-paused'}`}
                  />
                )}
              </div>
              <button
                type="button"
                className="sr-acc-head-btn"
                aria-expanded={activeIndex === 1}
                onClick={() => selectPanel(1)}
              >
                <span className="sr-acc-num">02</span>
                <span className="sr-acc-title">Ưu tiên</span>
                <span className="sr-acc-sub">lọc bỏ nhiễu, chỉ giữ tác động thật</span>
              </button>
              <div className="sr-acc-stage">
                <div className="sr-mini-win">
                  <div className="sr-mini-bar">
                    <div className="sr-mini-bar-left">
                      <strong>Phân loại mức độ ảnh hưởng theo Symbol AST</strong>
                    </div>
                    <span className="sr-win-pill is-emerald">Lọc nhiễu Hub</span>
                  </div>
                  <div className="sr-mini-body">
                    <div className="sr-anim-scan" aria-hidden="true" />
                    <div className="sr-win-stack">
                      <div className="sr-win-card is-err">
                        <div className="sr-win-card-top">
                          <span className="sr-win-pill is-err">Cao · Trực tiếp</span>
                          <code>1 bước</code>
                        </div>
                        <strong>Chạm thẳng hàm vừa sửa: <code>AuthService.link_github</code></strong>
                        <p><code>api/routes/auth.py</code> gọi trực tiếp hàm đổi tham số — ưu tiên kiểm tra đầu tiên.</p>
                      </div>

                      <div className="sr-win-card is-warn">
                        <div className="sr-win-card-top">
                          <span className="sr-win-pill is-warn">Trung bình · Test ưu tiên</span>
                          <code>Bộ test liên quan</code>
                        </div>
                        <strong>Bao phủ trực tiếp nhánh vừa thay đổi</strong>
                        <p><code>test_architecture_system.py · test_github_oauth.py</code></p>
                      </div>

                      <div className="sr-win-card is-dashed">
                        <div className="sr-win-card-top">
                          <span className="sr-win-pill is-muted">Tự động gom nhóm · Ưu tiên thấp</span>
                          <span className="sr-win-pill is-emerald">Gọn bảng đọc</span>
                        </div>
                        <p>Các file chỉ dùng symbol không đổi (vd: <code>AuthFailure</code>) được gom gọn, không làm loãng danh sách chính.</p>
                      </div>
                    </div>
                    <div className="sr-mini-footer">
                      <span>Tập trung trước vào nhánh có khả năng gây lỗi cao nhất</span>
                      <code>Deterministic AST</code>
                    </div>
                  </div>
                </div>
              </div>
            </article>

            {/* PANEL 03: HIỂU RÕ (DEFAULT ACTIVE) */}
            <article className={`sr-acc-panel${activeIndex === 2 ? ' is-active' : ''}`}>
              <div className="sr-acc-progress">
                {activeIndex === 2 && (
                  <div
                    key={`p2-${cycle}`}
                    className={`sr-acc-progress-fill ${autoPlay ? 'is-running' : 'is-paused'}`}
                  />
                )}
              </div>
              <button
                type="button"
                className="sr-acc-head-btn"
                aria-expanded={activeIndex === 2}
                onClick={() => selectPanel(2)}
              >
                <span className="sr-acc-num">03</span>
                <span className="sr-acc-title">Hiểu rõ</span>
                <span className="sr-acc-sub">ảnh hưởng từng commit</span>
              </button>
              <div className="sr-acc-stage">
                <div className="sr-mini-win">
                  <div className="sr-mini-bar">
                    <div className="sr-mini-bar-left">
                      <span className="sr-win-pill is-emerald">⚡ Đã cache</span>
                      <strong>Streamline architecture views &amp; OAuth</strong>
                    </div>
                    <code>smartregression-ai #78</code>
                  </div>

                  <div className="sr-p3-split">
                    <div className="sr-p3-rail">
                      <div className="sr-p3-tabs" aria-hidden="true">
                        <span className="is-on">Tầng</span>
                        <span>File</span>
                      </div>
                      <div className="sr-p3-nav">
                        <div className="sr-p3-nav-row is-on">
                          <span>◎ Tổng quan</span>
                          <span className="sr-win-pill is-emerald">Sẵn</span>
                        </div>
                        <div className="sr-p3-nav-row"><span>⚡ Bán kính ảnh hưởng</span></div>
                        <div className="sr-p3-nav-row"><span>◫ Chuỗi nhiều bước</span></div>
                        <div className="sr-p3-nav-row"><span>✨ Giải thích AI chung</span></div>
                      </div>
                      <div className="sr-p3-layers">
                        <div className="sr-p3-layer">
                          <strong>1. core/architecture_system</strong>
                          <small>1 hàm sửa · +4 −3</small>
                        </div>
                        <div className="sr-p3-layer is-focus">
                          <strong>2. application/architecture</strong>
                          <small>Ưu tiên cao · gọi trực tiếp</small>
                        </div>
                      </div>
                    </div>

                    <div className="sr-p3-pane">
                      <div className="sr-p3-pane-head">
                        <strong>Ảnh hưởng trực tiếp tới discover_system()</strong>
                        <small>Truy vết đúng hàm gọi và dòng import thực tế trong commit</small>
                      </div>

                      <div className="sr-diff-box">
                        <div className="sr-diff-bar">
                          <span>PY · core/architecture_system.py</span>
                          <span>dòng 1058–1064</span>
                        </div>
                        <div className="sr-diff-lines">
                          <div className="sr-diff-line"><span>1058</span><span>def discover_system(url, commit, sources):</span></div>
                          <div className="sr-diff-line"><span>1059</span><span>    views = []</span></div>
                          <div className="sr-diff-line is-del sr-anim-diff-glow"><span>1061</span><span>-   environments = sorted(envs - &#123;&quot;application&quot;&#125;)</span></div>
                          <div className="sr-diff-line is-add"><span>1061</span><span>+   environments = sorted(envs - &#123;&quot;application&quot;, &quot;ci&quot;, &quot;local&quot;&#125;)</span></div>
                        </div>
                      </div>

                      <div className="sr-ai-callout">
                        <div className="sr-ai-callout-top">
                          <strong>✨ Giải thích AI dùng chung (Opt-In)</strong>
                          <span className="sr-win-pill is-emerald">Đã lưu cache</span>
                        </div>
                        <p>
                          <code>application/architecture_system.py</code> gọi trực tiếp <code>discover_system</code> — ưu tiên chạy lại <code>test_architecture_system.py</code>.
                        </p>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </article>

            {/* PANEL 04: CẢNH BÁO 2 CHIỀU */}
            <article className={`sr-acc-panel${activeIndex === 3 ? ' is-active' : ''}`}>
              <div className="sr-acc-progress">
                {activeIndex === 3 && (
                  <div
                    key={`p3-${cycle}`}
                    className={`sr-acc-progress-fill ${autoPlay ? 'is-running' : 'is-paused'}`}
                  />
                )}
              </div>
              <button
                type="button"
                className="sr-acc-head-btn"
                aria-expanded={activeIndex === 3}
                onClick={() => selectPanel(3)}
              >
                <span className="sr-acc-num">04</span>
                <span className="sr-acc-title">Cảnh báo</span>
                <span className="sr-acc-sub">đúng người phụ trách &amp; xác nhận 2 chiều</span>
              </button>
              <div className="sr-acc-stage">
                <div className="sr-mini-win">
                  <div className="sr-mini-bar">
                    <div className="sr-mini-bar-left">
                      <strong>Thông báo ảnh hưởng chéo theo phạm vi phụ trách</strong>
                    </div>
                    <span className="sr-win-pill is-emerald">Đúng người</span>
                  </div>
                  <div className="sr-mini-body">
                    <div className="sr-win-stack">
                      <div className="sr-win-card">
                        <div className="sr-win-card-top">
                          <strong>@KaiTrann đẩy commit <code>dda8c08</code></strong>
                          <span className="sr-win-pill is-emerald">Nguồn sửa</span>
                        </div>
                        <p>Thay đổi <code>backend/src/smartregression/core/architecture_system.py</code></p>
                      </div>

                      <div style={{ display: 'flex', justifyContent: 'center' }} aria-hidden="true">
                        <svg width="260" height="24" viewBox="0 0 260 24">
                          <line x1="16" y1="12" x2="240" y2="12" stroke="#34d399" strokeWidth="2" className="sr-anim-dash" />
                          <polygon points="242,12 233,7 233,17" fill="#34d399" />
                        </svg>
                      </div>

                      <div className="sr-win-card is-emerald">
                        <div className="sr-win-card-top">
                          <strong>@hoanghuy-05 · Phụ trách <code>application/</code></strong>
                          <span className="sr-win-pill is-emerald">✓ Đã xác nhận an toàn</span>
                        </div>
                        <p>Nhận thông báo đích danh → mở chế độ <strong>Chỉ vùng của tôi</strong> → phản hồi 2 chiều ngay cho tác giả.</p>
                      </div>

                      <div className="sr-win-card is-dashed">
                        <div className="sr-win-card-top">
                          <strong>Thành viên khác · Phụ trách <code>docs/</code></strong>
                          <span className="sr-win-pill is-muted">0 ảnh hưởng · Không làm phiền</span>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </article>

            {/* PANEL 05: KIỂM THỬ HỒI QUY */}
            <article className={`sr-acc-panel${activeIndex === 4 ? ' is-active' : ''}`}>
              <div className="sr-acc-progress">
                {activeIndex === 4 && (
                  <div
                    key={`p4-${cycle}`}
                    className={`sr-acc-progress-fill ${autoPlay ? 'is-running' : 'is-paused'}`}
                  />
                )}
              </div>
              <button
                type="button"
                className="sr-acc-head-btn"
                aria-expanded={activeIndex === 4}
                onClick={() => selectPanel(4)}
              >
                <span className="sr-acc-num">05</span>
                <span className="sr-acc-title">Kiểm thử</span>
                <span className="sr-acc-sub">chọn đúng regression test cần chạy</span>
              </button>
              <div className="sr-acc-stage">
                <div className="sr-mini-win">
                  <div className="sr-mini-bar">
                    <div className="sr-mini-bar-left">
                      <strong>Bộ kiểm thử hồi quy được chọn lọc</strong>
                    </div>
                    <span className="sr-win-pill is-emerald">Ưu tiên chạy trước</span>
                  </div>
                  <div className="sr-mini-body">
                    <div className="sr-win-stack">
                      <div className="sr-test-row">
                        <span>✓ test_architecture_system.py</span>
                        <span style={{ color: '#34d399' }}>Trực tiếp</span>
                      </div>
                      <div className="sr-test-row">
                        <span>✓ test_architecture_v2.py</span>
                        <span style={{ color: '#34d399' }}>Trực tiếp</span>
                      </div>
                      <div className="sr-test-row is-next">
                        <span>▶ test_architecture_services.py</span>
                        <span style={{ color: '#fbbf24' }}>Liên quan 2 bước</span>
                      </div>
                    </div>

                    <div className="sr-win-stack">
                      <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 11.5, color: '#94a3b8' }}>
                        <span>Thu hẹp phạm vi test cần kiểm tra trước khi merge</span>
                        <strong style={{ color: '#34d399' }}>Giữ nguyên test hiện có</strong>
                      </div>
                      <div className="sr-test-progress-track">
                        <div className="sr-test-progress-bar sr-anim-test-fill" />
                      </div>
                      <div className="sr-cmd-box">
                        <span>$ {SAMPLE_PYTEST_CMD}</span>
                        <button type="button" className="sr-cmd-copy" onClick={copySampleCommand}>
                          {copiedCmd ? 'Đã chép ✓' : 'Sao chép'}
                        </button>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </article>
          </div>

          {/* Showcase footer controls + bottom-right Pause/Play button */}
          <div className="sr-accordion-controls">
            <div className="sr-accordion-caption">
              <span>Đang xem: <strong>{currentStep.caption}</strong></span>
              <span aria-hidden="true">·</span>
              <Link to={projectsHref}>Thử trực tiếp trên dự án của bạn →</Link>
            </div>
            <div className="sr-accordion-right">
              <div className="sr-step-dots" role="tablist" aria-label="Chọn bước minh họa">
                {STEPS.map(step => (
                  <button
                    key={step.index}
                    type="button"
                    role="tab"
                    aria-selected={activeIndex === step.index}
                    aria-label={`Xem bước ${step.caption}`}
                    className={`sr-step-dot${activeIndex === step.index ? ' is-active' : ''}`}
                    onClick={() => selectPanel(step.index)}
                  />
                ))}
              </div>
              <button
                type="button"
                className="sr-pause-btn"
                aria-pressed={!autoPlay}
                aria-label={autoPlay ? 'Tạm dừng chuyển tự động' : 'Tiếp tục chuyển tự động'}
                title={autoPlay ? 'Tạm dừng chuyển tự động' : 'Tiếp tục chuyển tự động'}
                onClick={() => setAutoPlay(prev => !prev)}
              >
                {autoPlay ? '❚❚' : '▶'}
              </button>
            </div>
          </div>
        </section>

        <section className="sr-home-pillars" aria-label="Điểm cốt lõi của SmartRegression AI">
          <article className="sr-home-pillar">
            <span className="sr-home-pillar-num">01 · NHẬP REPO GITHUB</span>
            <h2>Không cần cài plugin phức tạp</h2>
            <p>
              Gắn URL repo GitHub public để dựng cây kiến trúc dịch vụ AST, lưu cache tự động vào PostgreSQL và mở lại tức thì ở lần xem sau.
            </p>
          </article>
          <article className="sr-home-pillar">
            <span className="sr-home-pillar-num">02 · PHỐI HỢP THEO MODULE</span>
            <h2>Báo đúng người, xác nhận 2 chiều</h2>
            <p>
              Mỗi thành viên chọn thư mục phụ trách qua menu chọn nhanh; chỉ khi commit chạm mức Cao hoặc Trung bình hệ thống mới cảnh báo.
            </p>
          </article>
          <article className="sr-home-pillar">
            <span className="sr-home-pillar-num">03 · BẰNG CHỨNG MINH BẠCH</span>
            <h2>Phân tích tĩnh dẫn đầu, AI chỉ bổ trợ</h2>
            <p>
              Mọi đường ảnh hưởng đều chỉ rõ dòng import và chỗ gọi hàm thật trong mã nguồn; giải thích AI opt-in được lưu chia sẻ cho cả nhóm.
            </p>
          </article>
        </section>

        <footer className="sr-home-footer">
          <span>SmartRegression AI — Phân tích ảnh hưởng có bằng chứng &amp; chọn kiểm thử hồi quy</span>
          <div className="sr-home-footer-links">
            <Link to="/reports">Mở báo cáo JSON offline</Link>
            <Link to={workspaceHref}>{signedIn ? 'Không gian cá nhân' : 'Đăng nhập tài khoản'}</Link>
          </div>
        </footer>
      </main>
    </div>
  )
}
