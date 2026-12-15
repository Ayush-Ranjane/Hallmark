import { Activity, CircleAlert, CircleCheck, ClipboardList, Files, Plus } from 'lucide-react'
import { useEffect, useState } from 'react'
import {
  Bar, BarChart, CartesianGrid, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { Link } from 'react-router-dom'

import { getDashboardSummary } from '../services/api.js'
import { utcDateBounds } from '../utils/dateFilters.js'
import '../styles/dashboard.css'

const integer = new Intl.NumberFormat('en')
const percent = new Intl.NumberFormat('en', { style: 'percent', maximumFractionDigits: 1 })
const dayFormat = new Intl.DateTimeFormat('en', { month: 'short', day: 'numeric', timeZone: 'UTC' })
const timeFormat = new Intl.DateTimeFormat('en', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'UTC' })
const axisTick = { fill: 'var(--text-muted)', fontSize: 12 }
const tooltipStyle = { background: 'var(--surface-raised)', color: 'var(--text)', borderColor: 'var(--border)' }

function dateFilters(start, end) {
  return { recent_limit: 5, ...utcDateBounds(start, end) }
}

function DashboardFilters({ onApply }) {
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const [error, setError] = useState('')

  function apply(event) {
    event.preventDefault()
    if (start && end && start > end) {
      setError('Start date must be on or before the end date.')
      return
    }
    setError('')
    onApply(dateFilters(start, end))
  }

  function clear() {
    setStart('')
    setEnd('')
    setError('')
    onApply(dateFilters('', ''))
  }

  return (
    <form className="dashboard-filters" onSubmit={apply} aria-label="Dashboard date range">
      <label>Start date (UTC)
        <input type="date" value={start} onChange={(event) => setStart(event.target.value)} max={end || undefined} />
      </label>
      <label>End date (UTC)
        <input type="date" value={end} onChange={(event) => setEnd(event.target.value)} min={start || undefined} />
      </label>
      <button className="button button--accent" type="submit">Apply</button>
      <button className="button" type="button" onClick={clear}>Clear</button>
      {error && <p role="alert">{error}</p>}
    </form>
  )
}

function Metrics({ summary }) {
  const values = [
    [ClipboardList, 'Total inspections', integer.format(summary.total_inspections), 'neutral'],
    [CircleAlert, 'Defective', integer.format(summary.defective_count), 'defective'],
    [CircleCheck, 'Non-defective', integer.format(summary.non_defective_count), 'clear'],
    [Activity, 'Observed defect rate', summary.observed_defect_rate === null ? '—' : percent.format(summary.observed_defect_rate), 'neutral'],
  ]
  return (
    <dl className="dashboard-metrics" aria-label="Inspection metrics">
      {values.map(([Icon, label, value, tone]) => (
        <div className="dashboard-panel metric" key={label} data-tone={tone}>
          <dt><span>{label}</span><Icon size={18} aria-hidden="true" /></dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  )
}

function VolumeChart({ points }) {
  return (
    <section className="dashboard-panel dashboard-chart" aria-labelledby="volume-heading">
      <h2 id="volume-heading">Inspection volume</h2>
      <p>Saved inspections per day (UTC)</p>
      {points.length ? <>
        <div className="dashboard-chart__plot">
          <ResponsiveContainer width="100%" height="100%" minWidth={0}>
            <BarChart data={points} margin={{ top: 14, right: 12, bottom: 2, left: 0 }}>
              <CartesianGrid stroke="var(--border)" vertical={false} />
              <XAxis dataKey="date_utc" tick={axisTick} tickFormatter={(value) => dayFormat.format(new Date(value))} />
              <YAxis width={40} allowDecimals={false} tick={axisTick} />
              <Tooltip contentStyle={tooltipStyle} labelFormatter={(value) => dayFormat.format(new Date(value))} />
              <Bar dataKey="inspection_count" name="Inspections" fill="var(--accent)" radius={[3, 3, 0, 0]} isAnimationActive={false} />
            </BarChart>
          </ResponsiveContainer>
        </div>
        <details className="dashboard-chart__data">
          <summary>Daily counts</summary>
          <dl>{points.map(({ date_utc, inspection_count }) => (
            <div key={date_utc}><dt>{date_utc}</dt><dd>{integer.format(inspection_count)}</dd></div>
          ))}</dl>
        </details>
      </> : <p className="dashboard-empty">No inspection volume for this date range.</p>}
    </section>
  )
}

function DistributionChart({ summary }) {
  const categories = [
    { name: 'Defective', count: summary.defective_count, fill: 'var(--danger)' },
    { name: 'Non-defective', count: summary.non_defective_count, fill: 'var(--success)' },
  ]
  return (
    <section className="dashboard-panel dashboard-chart" aria-labelledby="distribution-heading">
      <h2 id="distribution-heading">Defect distribution</h2>
      <p>Classification of saved inspections</p>
      {summary.total_inspections > 0 ? <>
        <div className="dashboard-chart__donut">
          <ResponsiveContainer width="100%" height="100%" minWidth={0}>
            <PieChart>
              <Pie data={categories} dataKey="count" nameKey="name" innerRadius="62%" outerRadius="86%" stroke="var(--surface)" isAnimationActive={false} />
              <Tooltip contentStyle={tooltipStyle} />
            </PieChart>
          </ResponsiveContainer>
        </div>
        <ul className="distribution-legend">
          {categories.map(({ name, count, fill }) => (
            <li key={name}>
              <span className="distribution-swatch" style={{ background: fill }} aria-hidden="true" />
              <span>{name}</span><strong>{integer.format(count)}</strong>
            </li>
          ))}
        </ul>
      </> : <p className="dashboard-empty">No classifications for this date range.</p>}
    </section>
  )
}

function RecentInspections({ items }) {
  return (
    <section className="dashboard-panel" aria-labelledby="recent-heading">
      <div className="dashboard-panel__heading">
        <h2 id="recent-heading">Recent inspections</h2>
        <Link to="/history">View history</Link>
      </div>
      {items.length ? (
        <div className="dashboard-table" tabIndex={0} role="region" aria-label="Recent inspection results">
          <table>
            <thead><tr><th scope="col">File</th><th scope="col">Prediction</th><th scope="col">Defect score</th><th scope="col">Model</th><th scope="col">Saved (UTC)</th></tr></thead>
            <tbody>
              {items.map((item) => (
                <tr key={item.inspection_id}>
                  <td title={item.filename}>{item.filename}</td>
                  <td><span className="prediction-label" data-tone={item.predicted_class === 1 ? 'defective' : 'clear'}>{item.label}</span></td>
                  <td>{percent.format(item.defect_probability)}</td>
                  <td>{item.model_version}</td>
                  <td><time dateTime={item.created_at}>{timeFormat.format(new Date(item.created_at))}</time></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : <p className="dashboard-empty">No saved inspections for this date range.</p>}
    </section>
  )
}

export default function Dashboard() {
  const [filters, setFilters] = useState(() => dateFilters('', ''))
  const [state, setState] = useState({ status: 'loading' })

  useEffect(() => {
    const controller = new AbortController()
    getDashboardSummary(filters, controller.signal).then((data) => {
      if (!controller.signal.aborted) setState({ status: 'success', data })
    }).catch(() => {
      if (!controller.signal.aborted) setState({ status: 'error' })
    })
    return () => controller.abort()
  }, [filters])

  function load(nextFilters) {
    setState({ status: 'loading' })
    setFilters({ ...nextFilters })
  }

  return (
    <div className="dashboard">
      <header className="dashboard-heading">
        <h1>Dashboard</h1>
        <div className="dashboard-quick-actions">
          <Link to="/inspection" className="button"><Plus size={16} aria-hidden="true" /> New inspection</Link>
          <Link to="/batch-inspection" className="button"><Files size={16} aria-hidden="true" /> New batch</Link>
        </div>
        <DashboardFilters onApply={load} />
      </header>
      {state.status === 'loading' && <p className="dashboard-panel dashboard-state" role="status">Loading inspection summary…</p>}
      {state.status === 'error' && (
        <section className="dashboard-panel dashboard-state" aria-labelledby="dashboard-error">
          <h2 id="dashboard-error" role="alert">Inspection summary unavailable</h2>
          <p>Check that the Hallmark API and its database are running, then try again.</p>
          <button className="button" type="button" onClick={() => load(filters)}>Retry</button>
        </section>
      )}
      {state.status === 'success' && <>
        <Metrics summary={state.data} />
        <div className="dashboard-charts">
          <VolumeChart points={state.data.volume_trend} />
          <DistributionChart summary={state.data} />
        </div>
        <RecentInspections items={state.data.recent_inspections} />
      </>}
    </div>
  )
}
