import { ChartNoAxesCombined, ChevronRight, Files, FileText, History, LayoutDashboard, Menu, PanelLeft, ScanLine, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'

import Brand from '../components/common/Brand.jsx'
import HealthIndicator from '../components/common/HealthIndicator.jsx'
import ThemeToggle from '../components/common/ThemeToggle.jsx'

const workspacePages = [
  { path: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { path: '/inspection', label: 'Single inspection', icon: ScanLine },
  { path: '/batch-inspection', label: 'Batch inspection', icon: Files },
  { path: '/history', label: 'Inspection history', icon: History },
  { path: '/analytics', label: 'Analytics', icon: ChartNoAxesCombined },
  { path: '/reports', label: 'Reports', icon: FileText },
]

function WorkspaceNav({ onNavigate }) {
  return (
    <nav className="workspace-nav" aria-label="Workspace navigation">
      {workspacePages.map(({ path, label, icon: Icon }) => (
        <NavLink key={path} to={path} end onClick={onNavigate} aria-label={label} title={label}>
          <Icon size={18} aria-hidden="true" />
          <span>{label}</span>
        </NavLink>
      ))}
    </nav>
  )
}

export default function WorkspaceLayout({ theme, onToggleTheme }) {
  const [collapsed, setCollapsed] = useState(false)
  const [drawerOpen, setDrawerOpen] = useState(false)
  const drawer = useRef(null)
  const { pathname } = useLocation()
  const page = pathname.startsWith('/history/')
    ? 'Inspection details'
    : workspacePages.find(({ path }) => path === pathname)?.label

  useEffect(() => {
    const desktop = window.matchMedia('(min-width: 48rem)')
    const closeOnDesktop = (event) => {
      if (event.matches) drawer.current?.close()
    }
    desktop.addEventListener('change', closeOnDesktop)
    return () => desktop.removeEventListener('change', closeOnDesktop)
  }, [])

  function openDrawer() {
    drawer.current.showModal()
    setDrawerOpen(true)
  }

  return (
    <div className="workspace-layout" data-collapsed={collapsed}>
      <a className="skip-link" href="#main-content">Skip to content</a>
      <aside className="workspace-sidebar" id="workspace-sidebar">
        <Brand />
        <WorkspaceNav />
      </aside>
      <div className="workspace-content">
        <header className="workspace-header">
          <button
            type="button"
            className="icon-button desktop-menu"
            aria-controls="workspace-sidebar"
            aria-expanded={!collapsed}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            onClick={() => setCollapsed((value) => !value)}
          >
            <PanelLeft size={18} aria-hidden="true" />
          </button>
          <button
            type="button"
            className="icon-button mobile-menu"
            aria-controls="workspace-drawer"
            aria-expanded={drawerOpen}
            aria-label="Open workspace navigation"
            onClick={openDrawer}
          >
            <Menu size={19} aria-hidden="true" />
          </button>
          <nav className="breadcrumbs" aria-label="Breadcrumb">
            <span>Workspace</span>
            <ChevronRight size={14} aria-hidden="true" />
            <span aria-current="page">{page}</span>
          </nav>
          <div className="header-actions">
            <HealthIndicator />
            <ThemeToggle theme={theme} onToggleTheme={onToggleTheme} />
          </div>
        </header>
        <main id="main-content" tabIndex={-1} className="workspace-main"><Outlet /></main>
      </div>
      <dialog
        ref={drawer}
        className="workspace-drawer"
        id="workspace-drawer"
        aria-label="Workspace navigation"
        onClose={() => setDrawerOpen(false)}
      >
        <div className="workspace-drawer__header">
          <Brand />
          <button
            type="button"
            className="icon-button"
            aria-label="Close workspace navigation"
            onClick={() => drawer.current.close()}
          >
            <X size={18} aria-hidden="true" />
          </button>
        </div>
        <WorkspaceNav onNavigate={() => drawer.current.close()} />
      </dialog>
    </div>
  )
}
