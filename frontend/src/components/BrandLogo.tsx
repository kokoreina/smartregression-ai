export function BrandLogo({ size = 36, className = '' }: { size?: number; className?: string }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 40 40"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
      focusable="false"
      className={className ? `brand-logo-svg ${className}` : 'brand-logo-svg'}
    >
      <rect x="2" y="2" width="36" height="36" rx="11" fill="#0B1614" stroke="#10B981" strokeWidth="2" />
      <path d="M20 8.5L31 28.5H9L20 8.5Z" stroke="#F8FAFC" strokeWidth="2.3" strokeLinejoin="round" />
      <path d="M20 8.5V21.5M20 21.5L13 26.5M20 21.5L27 26.5" stroke="#34D399" strokeWidth="2.2" strokeLinecap="round" />
      <circle cx="20" cy="21.5" r="3.2" fill="#34D399" />
      <circle cx="20" cy="9.5" r="2.3" fill="#F8FAFC" />
      <circle cx="10.2" cy="28" r="2.3" fill="#F8FAFC" />
      <circle cx="29.8" cy="28" r="2.3" fill="#F8FAFC" />
    </svg>
  )
}
