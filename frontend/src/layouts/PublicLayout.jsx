import { ArrowUpRight } from 'lucide-react'
import { Link, NavLink, Outlet } from 'react-router-dom'

import Brand from '../components/common/Brand.jsx'
import ThemeToggle from '../components/common/ThemeToggle.jsx'

export default function PublicLayout({ theme, onToggleTheme }) {
  return (
    <div className="public-layout">
      <a className="skip-link" href="#main-content">Skip to content</a>
      <header className="public-header">
        <div className="public-header__inner">
          <Brand />
          <nav className="public-nav" aria-label="Public navigation">
            <NavLink to="/" end>Home</NavLink>
            <NavLink to="/about">About</NavLink>
            <NavLink to="/how-it-works">How It Works</NavLink>
          </nav>
          <div className="header-actions">
            <ThemeToggle theme={theme} onToggleTheme={onToggleTheme} />
            <Link className="button" to="/inspection">
              Workspace <ArrowUpRight size={15} aria-hidden="true" />
            </Link>
          </div>
        </div>
      </header>
      <main id="main-content" tabIndex={-1} className="public-main"><Outlet /></main>
      <footer className="public-footer">
        <div className="public-footer__inner">
          <p>Predictions support human review.</p>
          <a href="https://github.com/Ayush-Ranjane/Hallmark">GitHub</a>
        </div>
      </footer>
    </div>
  )
}
