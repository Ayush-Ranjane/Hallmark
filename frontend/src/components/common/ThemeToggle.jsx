import { Moon, Sun } from 'lucide-react'

export default function ThemeToggle({ theme, onToggleTheme }) {
  const dark = theme === 'dark'
  const label = dark ? 'Switch to light theme' : 'Switch to dark theme'
  const Icon = dark ? Sun : Moon

  return (
    <button className="icon-button" type="button" onClick={onToggleTheme} aria-label={label} title={label}>
      <Icon size={18} aria-hidden="true" />
    </button>
  )
}
