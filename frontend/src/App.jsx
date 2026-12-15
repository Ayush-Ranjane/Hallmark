import { lazy, Suspense, useLayoutEffect, useState } from 'react'
import { BrowserRouter, Link, Route, Routes } from 'react-router-dom'

import PublicLayout from './layouts/PublicLayout.jsx'
import WorkspaceLayout from './layouts/WorkspaceLayout.jsx'
import About from './pages/About.jsx'
import Home from './pages/Home.jsx'
import HowItWorks from './pages/HowItWorks.jsx'
import './styles/layouts.css'
import './styles/public.css'

const THEME_KEY = 'hallmark.theme'
const Dashboard = lazy(() => import('./pages/Dashboard.jsx'))
const SingleInspection = lazy(() => import('./pages/SingleInspection.jsx'))
const BatchInspection = lazy(() => import('./pages/BatchInspection.jsx'))
const InspectionHistory = lazy(() => import('./pages/InspectionHistory.jsx'))
const InspectionDetail = lazy(() => import('./pages/InspectionDetail.jsx'))
const Analytics = lazy(() => import('./pages/Analytics.jsx'))
const Reports = lazy(() => import('./pages/Reports.jsx'))

function readTheme() {
  try {
    return localStorage.getItem(THEME_KEY) === 'light' ? 'light' : 'dark'
  } catch {
    return 'dark'
  }
}

export default function App() {
  const [theme, setTheme] = useState(readTheme)

  useLayoutEffect(() => {
    document.documentElement.dataset.theme = theme
    document.querySelector('meta[name="theme-color"]').content = theme === 'light' ? '#f4f6f9' : '#0f141b'
    try {
      localStorage.setItem(THEME_KEY, theme)
    } catch {
      // The selected palette still works when browser storage is unavailable.
    }
  }, [theme])

  const themeControls = {
    theme,
    onToggleTheme: () => setTheme((current) => current === 'dark' ? 'light' : 'dark'),
  }

  return (
    <BrowserRouter>
      <Routes>
        <Route element={<PublicLayout {...themeControls} />}>
          <Route index element={<Home />} />
          <Route path="about" element={<About />} />
          <Route path="how-it-works" element={<HowItWorks />} />
          <Route path="*" element={
            <section className="public-intro">
              <h1>Page not found</h1>
              <Link className="button button--accent" to="/">Go to home</Link>
            </section>
          } />
        </Route>
        <Route element={<WorkspaceLayout {...themeControls} />}>
          <Route path="reports" element={
            <Suspense fallback={<p role="status">Loading reports…</p>}>
              <Reports />
            </Suspense>
          } />
          <Route path="analytics" element={
            <Suspense fallback={<p role="status">Loading analytics…</p>}>
              <Analytics />
            </Suspense>
          } />
          <Route path="dashboard" element={
            <Suspense fallback={<p role="status">Loading dashboard…</p>}>
              <Dashboard />
            </Suspense>
          } />
          <Route path="inspection" element={
            <Suspense fallback={<p role="status">Loading inspection…</p>}>
              <SingleInspection />
            </Suspense>
          } />
          <Route path="batch-inspection" element={
            <Suspense fallback={<p role="status">Loading batch inspection…</p>}>
              <BatchInspection />
            </Suspense>
          } />
          <Route path="history" element={
            <Suspense fallback={<p role="status">Loading inspection history…</p>}>
              <InspectionHistory />
            </Suspense>
          } />
          <Route path="history/:inspectionId" element={
            <Suspense fallback={<p role="status">Loading inspection details…</p>}>
              <InspectionDetail />
            </Suspense>
          } />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
