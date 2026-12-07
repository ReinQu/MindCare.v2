import type { ReactNode } from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import { useTheme } from '../hooks/useTheme'
import Disclaimer from './Disclaimer'
import { Button } from './ui/Button'

interface AppShellProps {
  children: ReactNode
}

function BrandLogo() {
  return (
    <svg
      className="app-brand-mark"
      viewBox="0 0 36 36"
      fill="none"
      aria-hidden="true"
    >
      <rect width="36" height="36" rx="10" fill="var(--accent)" />
      <path
        d="M7 20C9.8 20 10.8 11.5 13.8 11.5C16.8 11.5 17.6 24 20.6 24C23.2 24 24.2 18 27 18"
        stroke="var(--on-accent)"
        strokeWidth="2.2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="28.5" cy="18" r="2.4" fill="var(--brand-tint)" />
    </svg>
  )
}

function NavIcon({
  name,
}: {
  name: 'home' | 'chat' | 'wiki' | 'history' | 'trend' | 'explore' | 'privacy' | 'settings'
}) {
  const props = {
    width: 17,
    height: 17,
    viewBox: '0 0 24 24',
    fill: 'none',
    stroke: 'currentColor',
    strokeWidth: 1.8,
    strokeLinecap: 'round' as const,
    strokeLinejoin: 'round' as const,
    'aria-hidden': true,
  }

  switch (name) {
    case 'home':
      return (
        <svg {...props}>
          <path d="M3 10.5 12 3l9 7.5" />
          <path d="M5 9.5V20h14V9.5" />
        </svg>
      )
    case 'chat':
      return (
        <svg {...props}>
          <path d="M21 15a4 4 0 0 1-4 4H8l-5 3V7a4 4 0 0 1 4-4h10a4 4 0 0 1 4 4z" />
        </svg>
      )
    case 'wiki':
      return (
        <svg {...props}>
          <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20" />
          <path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" />
        </svg>
      )
    case 'history':
      return (
        <svg {...props}>
          <circle cx="12" cy="12" r="9" />
          <path d="M12 7v5l3 2" />
        </svg>
      )
    case 'trend':
      return (
        <svg {...props}>
          <polyline points="3 17 9 11 13 15 21 7" />
          <polyline points="15 7 21 7 21 13" />
        </svg>
      )
    case 'explore':
      return (
        <svg {...props}>
          <circle cx="12" cy="12" r="9" />
          <polygon points="15.5 8.5 13.5 13.5 8.5 15.5 10.5 10.5 15.5 8.5" />
        </svg>
      )
    case 'privacy':
      return (
        <svg {...props}>
          <path d="M12 3 5 6v6c0 4.5 3 7.5 7 9 4-1.5 7-4.5 7-9V6l-7-3z" />
        </svg>
      )
    case 'settings':
      return (
        <svg {...props}>
          <circle cx="12" cy="12" r="3" />
          <path d="M12 2v3M12 19v3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M2 12h3M19 12h3M4.9 19.1 7 17M17 7l2.1-2.1" />
        </svg>
      )
  }
}

const NAV_ITEMS = [
  { to: '/', label: '首页', end: true, icon: 'home' as const },
  { to: '/chat', label: '问答', end: false, icon: 'chat' as const },
  { to: '/wiki', label: '知识库', end: false, icon: 'wiki' as const },
  { to: '/history', label: '历史', end: false, icon: 'history' as const },
  { to: '/trend', label: '趋势', end: false, icon: 'trend' as const },
  { to: '/explore', label: '探索', end: false, icon: 'explore' as const },
  { to: '/privacy', label: '隐私', end: false, icon: 'privacy' as const },
  { to: '/settings', label: '设置', end: false, icon: 'settings' as const },
]

export function AppShell({ children }: AppShellProps) {
  const { theme, toggleTheme } = useTheme()

  return (
    <div className="app-shell">
      <a href="#main-content" className="skip-link">
        跳到主要内容
      </a>

      <aside className="app-sidebar no-print" aria-label="侧边导航">
        <div className="app-sidebar-top">
          <NavLink to="/" className="app-brand">
            <BrandLogo />
            <span>
              <span className="app-brand-title">MindCare 心迹</span>
              <span className="app-brand-sub">心理自助参考</span>
            </span>
          </NavLink>

          <nav className="app-nav" aria-label="主导航">
            {NAV_ITEMS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  `app-nav-link ${isActive ? 'is-active' : ''}`.trim()
                }
              >
                <NavIcon name={item.icon} />
                <span>{item.label}</span>
              </NavLink>
            ))}
          </nav>
        </div>

        <div className="app-sidebar-bottom">
          <div className="sidebar-helpline">
            <p className="sidebar-helpline-title">24 小时求助热线</p>
            <p className="sidebar-helpline-links">
              <a href="tel:12356">12356</a> · <a href="tel:120">120</a> · <a href="tel:110">110</a>
            </p>
          </div>

          <Button
            variant="secondary"
            size="sm"
            className="sidebar-theme-btn"
            onClick={toggleTheme}
            aria-label={theme === 'dark' ? '切换到浅色模式' : '切换到深色模式'}
          >
            {theme === 'dark' ? '切换浅色外观' : '切换深色外观'}
          </Button>
        </div>
      </aside>

      <div className="app-workspace">
        <main id="main-content" className="app-shell-main">
          {children}
        </main>
        <Disclaimer />
      </div>
    </div>
  )
}

export function AppShellLayout() {
  return (
    <AppShell>
      <Outlet />
    </AppShell>
  )
}
