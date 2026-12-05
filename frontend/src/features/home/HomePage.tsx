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
    title: 'Lịch sử',
    sub: 'truy vết mọi lần phân tích theo từng commit',
    caption: '05 · Lịch sử phân tích theo commit',
    dropdownDesc: 'Gom nhóm theo ngày, xem lại từng phiên bản đã phân tích và mở lại báo cáo tức thì',
  },
] as const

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

  const [activeIndex, setActiveIndex] = useState(0)
  const [autoPlay, setAutoPlay] = useState(() => !prefersReducedMotion())
  const [cycle, setCycle] = useState(0)
  const [dropdownOpen, setDropdownOpen] = useState(false)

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

  const currentStep = STEPS[activeIndex] ?? STEPS[0]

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
                    <code>spring-petclinic/spring-petclinic-microservices</code>
                  </div>
                  <div className="sr-mini-body sr-mini-body-arch">
                    <div className="sr-anim-scan" aria-hidden="true" />
                    <svg
                      viewBox="0 0 640 314"
                      width="100%"
                      height="100%"
                      className="sr-arch-preview-svg"
                      aria-label="Sơ đồ kiến trúc microservice của spring-petclinic/spring-petclinic-microservices"
                    >
                      <defs>
                        <pattern id="srHomeArchDots" width="16" height="16" patternUnits="userSpaceOnUse">
                          <circle cx="2" cy="2" r="0.9" fill="#334155" opacity="0.45" />
                        </pattern>
                        <marker id="srArrowAmber" viewBox="0 0 8 8" refX="6.5" refY="4" markerWidth="5" markerHeight="5" orient="auto">
                          <path d="M1 1.5 L6.5 4 L1 6.5" fill="none" stroke="#f59e0b" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" />
                        </marker>
                        <marker id="srArrowTeal" viewBox="0 0 8 8" refX="6.5" refY="4" markerWidth="5" markerHeight="5" orient="auto">
                          <path d="M1 1.5 L6.5 4 L1 6.5" fill="none" stroke="#34d399" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" />
                        </marker>
                        <marker id="srArrowIndigo" viewBox="0 0 8 8" refX="6.5" refY="4" markerWidth="5" markerHeight="5" orient="auto">
                          <path d="M1 1.5 L6.5 4 L1 6.5" fill="none" stroke="#818cf8" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" />
                        </marker>
                      </defs>

                      {/* Archify subtle dot-grid backdrop */}
                      <rect x="0" y="0" width="640" height="314" rx="8" fill="url(#srHomeArchDots)" />

                      {/* 1. HTTP Proxy routes: api-gateway -> 4 domain services */}
                      <path d="M240 48 L240 65 L86 65 L86 80" stroke="#f59e0b" strokeWidth="1.5" fill="none" className="sr-anim-dash" markerEnd="url(#srArrowAmber)" />
                      <path d="M240 48 L240 80" stroke="#f59e0b" strokeWidth="1.5" fill="none" className="sr-anim-dash" markerEnd="url(#srArrowAmber)" />
                      <path d="M240 65 L392 65 L392 80" stroke="#f59e0b" strokeWidth="1.5" fill="none" className="sr-anim-dash" markerEnd="url(#srArrowAmber)" />
                      <path d="M392 65 L550 65 L550 80" stroke="#f59e0b" strokeWidth="1.5" fill="none" className="sr-anim-dash" markerEnd="url(#srArrowAmber)" />

                      {/* 2. Service discovery (HTTP/REST) -> discovery-server */}
                      <path d="M116 118 L116 136 L320 136 L320 150" stroke="#34d399" strokeWidth="1.35" fill="none" opacity="0.88" className="sr-anim-dash" markerEnd="url(#srArrowTeal)" />
                      <path d="M240 118 L240 136" stroke="#34d399" strokeWidth="1.35" fill="none" opacity="0.88" />
                      <path d="M392 118 L392 136" stroke="#34d399" strokeWidth="1.35" fill="none" opacity="0.88" />
                      <path d="M520 118 L520 136 L320 136" stroke="#34d399" strokeWidth="1.35" fill="none" opacity="0.88" />
                      <path d="M446 48 L468 48 L468 136" stroke="#64748b" strokeWidth="1.2" fill="none" opacity="0.85" />

                      {/* 3. Centralized config (HTTP/REST) -> config-server */}
                      <path d="M320 188 L320 208" stroke="#34d399" strokeWidth="1.35" fill="none" markerEnd="url(#srArrowTeal)" />
                      <path d="M86 118 L86 228 L244 228" stroke="#64748b" strokeWidth="1.2" fill="none" opacity="0.82" markerEnd="url(#srArrowTeal)" />
                      <path d="M210 118 L210 228" stroke="#64748b" strokeWidth="1.2" fill="none" opacity="0.72" />
                      <path d="M550 118 L550 228 L396 228" stroke="#64748b" strokeWidth="1.2" fill="none" opacity="0.82" markerEnd="url(#srArrowTeal)" />
                      <path d="M468 136 L468 228" stroke="#64748b" strokeWidth="1.2" fill="none" opacity="0.72" />

                      {/* 4. Database persistence (DB · mysql) -> mysql */}
                      <path d="M54 118 L54 288 L250 288" stroke="#818cf8" strokeWidth="1.4" fill="none" opacity="0.92" className="sr-anim-dash" markerEnd="url(#srArrowIndigo)" />
                      <path d="M424 118 L424 288" stroke="#818cf8" strokeWidth="1.35" fill="none" opacity="0.85" />
                      <path d="M582 118 L582 288 L390 288" stroke="#818cf8" strokeWidth="1.4" fill="none" opacity="0.92" className="sr-anim-dash" markerEnd="url(#srArrowIndigo)" />

                      {/* Subtle edge labels with pill backdrop */}
                      <rect x="130" y="57" width="66" height="15" rx="4" fill="#0b1322" stroke="#1e293b" strokeWidth="0.8" />
                      <text x="163" y="67.5" fill="#fbbf24" fontSize="8.5" fontFamily="monospace" textAnchor="middle">HTTP Proxy</text>

                      <rect x="285" y="128" width="70" height="15" rx="4" fill="#0b1322" stroke="#1e293b" strokeWidth="0.8" />
                      <text x="320" y="138.5" fill="#6ee7b7" fontSize="8.5" fontFamily="monospace" textAnchor="middle">HTTP/REST</text>

                      <rect x="132" y="220" width="60" height="15" rx="4" fill="#0b1322" stroke="#1e293b" strokeWidth="0.8" />
                      <text x="162" y="230.5" fill="#94a3b8" fontSize="8.5" fontFamily="monospace" textAnchor="middle">Config API</text>

                      <rect x="122" y="280" width="66" height="15" rx="4" fill="#0b1322" stroke="#1e293b" strokeWidth="0.8" />
                      <text x="155" y="290.5" fill="#a5b4fc" fontSize="8.5" fontFamily="monospace" textAnchor="middle">DB · mysql</text>

                      <rect x="454" y="280" width="66" height="15" rx="4" fill="#0b1322" stroke="#1e293b" strokeWidth="0.8" />
                      <text x="487" y="290.5" fill="#a5b4fc" fontSize="8.5" fontFamily="monospace" textAnchor="middle">DB · mysql</text>

                      {/* LAYER 1: Entry Gateway & Admin */}
                      <g>
                        <rect x="172" y="12" width="136" height="36" rx="8" fill="#261d0f" stroke="#d97706" strokeWidth="1.5" />
                        <circle cx="184" cy="24" r="3" fill="#f59e0b" />
                        <text x="240" y="27" fill="#f8fafc" fontSize="11" fontWeight="700" textAnchor="middle">api-gateway</text>
                        <text x="240" y="40" fill="#fbbf24" fontSize="8.8" fontFamily="monospace" textAnchor="middle">API Gateway</text>
                      </g>
                      <g>
                        <rect x="336" y="12" width="132" height="36" rx="8" fill="#0d2326" stroke="#25706a" strokeWidth="1.35" />
                        <circle cx="348" cy="24" r="3" fill="#2dd4bf" />
                        <text x="402" y="27" fill="#f8fafc" fontSize="11" fontWeight="700" textAnchor="middle">admin-server</text>
                        <text x="402" y="40" fill="#94a3b8" fontSize="8.8" fontFamily="monospace" textAnchor="middle">Java</text>
                      </g>

                      {/* LAYER 2: 4 Domain Microservices */}
                      <g>
                        <rect x="16" y="82" width="140" height="36" rx="8" fill="#0d2326" stroke="#25706a" strokeWidth="1.35" />
                        <circle cx="28" cy="94" r="2.8" fill="#2dd4bf" />
                        <text x="86" y="97" fill="#f8fafc" fontSize="10.5" fontWeight="700" textAnchor="middle">customers-service</text>
                        <text x="86" y="110" fill="#94a3b8" fontSize="8.8" fontFamily="monospace" textAnchor="middle">Java</text>
                      </g>
                      <g>
                        <rect x="172" y="82" width="136" height="36" rx="8" fill="#0d2326" stroke="#25706a" strokeWidth="1.35" />
                        <circle cx="184" cy="94" r="2.8" fill="#2dd4bf" />
                        <text x="240" y="97" fill="#f8fafc" fontSize="10.5" fontWeight="700" textAnchor="middle">genai-service</text>
                        <text x="240" y="110" fill="#94a3b8" fontSize="8.8" fontFamily="monospace" textAnchor="middle">Java</text>
                      </g>
                      <g>
                        <rect x="324" y="82" width="136" height="36" rx="8" fill="#0d2326" stroke="#25706a" strokeWidth="1.35" />
                        <circle cx="336" cy="94" r="2.8" fill="#2dd4bf" />
                        <text x="392" y="97" fill="#f8fafc" fontSize="10.5" fontWeight="700" textAnchor="middle">vets-service</text>
                        <text x="392" y="110" fill="#94a3b8" fontSize="8.8" fontFamily="monospace" textAnchor="middle">Java</text>
                      </g>
                      <g>
                        <rect x="476" y="82" width="148" height="36" rx="8" fill="#0d2326" stroke="#25706a" strokeWidth="1.35" />
                        <circle cx="488" cy="94" r="2.8" fill="#2dd4bf" />
                        <text x="550" y="97" fill="#f8fafc" fontSize="10.5" fontWeight="700" textAnchor="middle">visits-service</text>
                        <text x="550" y="110" fill="#94a3b8" fontSize="8.8" fontFamily="monospace" textAnchor="middle">Java</text>
                      </g>

                      {/* LAYER 3: Service Discovery */}
                      <g>
                        <rect x="246" y="152" width="148" height="36" rx="8" fill="#0d2621" stroke="#34d399" strokeWidth="1.4" />
                        <circle cx="258" cy="164" r="2.8" fill="#34d399" />
                        <text x="320" y="167" fill="#f8fafc" fontSize="10.5" fontWeight="700" textAnchor="middle">discovery-server</text>
                        <text x="320" y="180" fill="#6ee7b7" fontSize="8.8" fontFamily="monospace" textAnchor="middle">Java · Eureka</text>
                      </g>

                      {/* LAYER 4: Centralized Config */}
                      <g>
                        <rect x="246" y="210" width="148" height="36" rx="8" fill="#0d2326" stroke="#25706a" strokeWidth="1.35" />
                        <circle cx="258" cy="222" r="2.8" fill="#2dd4bf" />
                        <text x="320" y="225" fill="#f8fafc" fontSize="10.5" fontWeight="700" textAnchor="middle">config-server</text>
                        <text x="320" y="238" fill="#94a3b8" fontSize="8.8" fontFamily="monospace" textAnchor="middle">Java</text>
                      </g>

                      {/* LAYER 5: Database */}
                      <g>
                        <rect x="252" y="270" width="136" height="36" rx="8" fill="#1a1b38" stroke="#6366f1" strokeWidth="1.5" />
                        <circle cx="264" cy="282" r="3" fill="#818cf8" />
                        <text x="320" y="285" fill="#f8fafc" fontSize="11" fontWeight="700" textAnchor="middle">mysql</text>
                        <text x="320" y="298" fill="#a5b4fc" fontSize="8.8" fontFamily="monospace" textAnchor="middle">MySQL</text>
                      </g>
                    </svg>
                    <div className="sr-mini-footer">
                      <span className="sr-arch-legend">
                        <span className="sr-arch-legend-item"><i className="is-backend" />Backend 7</span>
                        <span className="sr-arch-legend-item"><i className="is-db" />Database 1</span>
                        <span className="sr-arch-legend-item"><i className="is-gateway" />Gateway 1</span>
                      </span>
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

            {/* PANEL 05: LỊCH SỬ PHÂN TÍCH */}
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
                <span className="sr-acc-title">Lịch sử</span>
                <span className="sr-acc-sub">truy vết mọi lần phân tích theo từng commit</span>
              </button>
              <div className="sr-acc-stage">
                <div className="sr-mini-win">
                  <div className="sr-mini-bar">
                    <div className="sr-mini-bar-left">
                      <strong>Lịch sử phân tích theo phiên bản</strong>
                    </div>
                    <span className="sr-win-pill is-emerald">Gom theo ngày</span>
                  </div>
                  <div className="sr-mini-body">
                    <div className="sr-hist-wrap">
                      <div className="sr-hist-date">Hôm nay · 5/12/2026 (2)</div>
                      <div className="sr-hist-card">
                        <div className="sr-hist-row">
                          <div className="sr-hist-left">
                            <span className="sr-hist-ico is-impact" aria-hidden="true">⇄</span>
                            <div className="sr-hist-text">
                              <div className="sr-hist-title-line">
                                <strong>Thay đổi &amp; ảnh hưởng</strong>
                                <span className="sr-hist-proj">SmartRegression</span>
                              </div>
                              <span>11 file đổi · d511aac → 09b43b2</span>
                            </div>
                          </div>
                          <div className="sr-hist-right">
                            <code className="sr-hist-sha"># 09b43b2</code>
                            <span className="sr-win-pill is-emerald">● Hoàn tất</span>
                            <span className="sr-hist-time">05:11:54</span>
                          </div>
                        </div>

                        <div className="sr-hist-row">
                          <div className="sr-hist-left">
                            <span className="sr-hist-ico" aria-hidden="true">⛁</span>
                            <div className="sr-hist-text">
                              <div className="sr-hist-title-line">
                                <strong>Đọc dữ liệu dự án</strong>
                                <span className="sr-hist-proj">SmartRegression</span>
                              </div>
                              <span>Đã đọc 489/489 tệp · AST sẵn sàng</span>
                            </div>
                          </div>
                          <div className="sr-hist-right">
                            <code className="sr-hist-sha"># 09b43b2</code>
                            <span className="sr-win-pill is-emerald">● Hoàn tất</span>
                            <span className="sr-hist-time">04:39:58</span>
                          </div>
                        </div>
                      </div>

                      <div className="sr-hist-date">Hôm qua · 4/12/2026 (1)</div>
                      <div className="sr-hist-card">
                        <div className="sr-hist-row">
                          <div className="sr-hist-left">
                            <span className="sr-hist-ico is-impact" aria-hidden="true">⇄</span>
                            <div className="sr-hist-text">
                              <div className="sr-hist-title-line">
                                <strong>Thay đổi &amp; ảnh hưởng</strong>
                                <span className="sr-hist-proj">SmartRegression</span>
                              </div>
                              <span>68 file đổi · 70bc4cf → e8114b6</span>
                            </div>
                          </div>
                          <div className="sr-hist-right">
                            <code className="sr-hist-sha"># e8114b6</code>
                            <span className="sr-win-pill is-warn">● Một phần</span>
                            <span className="sr-hist-time">11:54:42</span>
                          </div>
                        </div>
                      </div>
                    </div>

                    <div className="sr-mini-footer">
                      <span>Lưu trọn lịch sử commit, tiến trình AST &amp; mở lại báo cáo tức thì</span>
                      <code>Lọc theo loại &amp; mã SHA</code>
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
              Chủ dự án phân công thư mục phụ trách cho từng thành viên qua menu chọn nhanh; chỉ khi commit chạm mức Cao hoặc Trung bình hệ thống mới cảnh báo.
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
          <span>SmartRegression AI — Phân tích kiến trúc &amp; ảnh hưởng commit có bằng chứng</span>
          <div className="sr-home-footer-links">
            <Link to="/reports">Mở báo cáo JSON offline</Link>
            <Link to={workspaceHref}>{signedIn ? 'Không gian cá nhân' : 'Đăng nhập tài khoản'}</Link>
          </div>
        </footer>
      </main>
    </div>
  )
}
