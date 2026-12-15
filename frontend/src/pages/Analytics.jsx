import { useEffect, useState } from 'react'
import {
  Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'

import { getInspectionAnalytics } from '../services/api.js'
import { utcDateBounds } from '../utils/dateFilters.js'
import '../styles/dashboard.css'
import '../styles/analytics.css'

const integer = new Intl.NumberFormat('en')
const percent = new Intl.NumberFormat('en', { style: 'percent', maximumFractionDigits: 1 })
const decimal = new Intl.NumberFormat('en', { maximumFractionDigits: 2 })
const day = new Intl.DateTimeFormat('en', { month: 'short', day: 'numeric', timeZone: 'UTC' })
const tick = { fill: 'var(--text-muted)', fontSize: 12 }
const tooltip = { background: 'var(--surface-raised)', color: 'var(--text)', borderColor: 'var(--border)' }
const formatDay = (value) => day.format(new Date(value))
const formatRate = (value) => value === null ? '—' : percent.format(value)
const formatMs = (value) => value === null ? '—' : decimal.format(value) + ' ms'

function Filters({ onLoad }) {
  const [error, setError] = useState('')

  function apply(event) {
    event.preventDefault()
    const values = new FormData(event.currentTarget)
    const start = values.get('start')
    const end = values.get('end')
    if (start && end && start > end) {
      setError('Start date must be on or before the end date.')
      return
    }
    const modelVersion = values.get('model_version').trim()
    setError('')
    onLoad({ ...utcDateBounds(start, end), model_version: modelVersion || undefined })
  }

  return (
    <form className="dashboard-filters analytics-filters" aria-label="Analytics filters" onSubmit={apply} onReset={() => {
      setError('')
      onLoad({})
    }}>
      <label>Start date (UTC)<input name="start" type="date" /></label>
      <label>End date (UTC)<input name="end" type="date" /></label>
      <label>Model version<input name="model_version" placeholder="All versions" /></label>
      <button className="button button--accent" type="submit">Apply filters</button>
      <button className="button" type="reset">Clear</button>
      {error && <p role="alert">{error}</p>}
    </form>
  )
}

function DataTable({ columns, rows }) {
  return (
    <details className="dashboard-chart__data">
      <summary>View chart data</summary>
      <div className="dashboard-table" role="region" aria-label="Chart data" tabIndex={0}>
        <table>
          <thead><tr>{columns.map((title) => <th scope="col" key={title}>{title}</th>)}</tr></thead>
          <tbody>{rows.map(([label, ...values]) => (
            <tr key={label}><th scope="row">{label}</th>{values.map((value, index) => <td key={columns[index + 1]}>{value}</td>)}</tr>
          ))}</tbody>
        </table>
      </div>
    </details>
  )
}

function TrendChart({ daily }) {
  return (
    <section className="dashboard-panel dashboard-chart" aria-labelledby="analytics-trend">
      <h2 id="analytics-trend">Daily predictions (UTC)</h2>
      <div className="dashboard-chart__plot">
        <ResponsiveContainer width="100%" height="100%" minWidth={0}>
          <BarChart data={daily}>
            <CartesianGrid stroke="var(--border)" vertical={false} />
            <XAxis dataKey="date_utc" tickFormatter={formatDay} tick={tick} />
            <YAxis width={42} allowDecimals={false} tick={tick} />
            <Tooltip contentStyle={tooltip} labelFormatter={formatDay} />
            <Legend />
            <Bar dataKey="non_defective_count" name="Non-defective" stackId="predictions" fill="var(--success)" isAnimationActive={false} />
            <Bar dataKey="defective_count" name="Defective" stackId="predictions" fill="var(--danger)" isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <DataTable columns={['UTC date', 'Inspections', 'Defective', 'Non-defective', 'Observed defect rate']}
        rows={daily.map((point) => [
          point.date_utc, integer.format(point.sample_count), integer.format(point.defective_count),
          integer.format(point.non_defective_count), formatRate(point.observed_defect_rate),
        ])} />
    </section>
  )
}

function ScoreChart({ buckets }) {
  const data = buckets.map((bucket) => ({
    ...bucket,
    start: percent.format(bucket.lower_bound),
    range: percent.format(bucket.lower_bound) + ' to ' + percent.format(bucket.upper_bound)
      + (bucket.upper_inclusive ? ' (inclusive)' : ' (upper bound excluded)'),
  }))
  return (
    <section className="dashboard-panel dashboard-chart" aria-labelledby="analytics-scores">
      <h2 id="analytics-scores">Defect score distribution</h2>
      <p>Each bar starts at the score shown on the horizontal axis.</p>
      <div className="dashboard-chart__plot">
        <ResponsiveContainer width="100%" height="100%" minWidth={0}>
          <BarChart data={data}>
            <CartesianGrid stroke="var(--border)" vertical={false} />
            <XAxis dataKey="start" tick={tick} />
            <YAxis width={42} allowDecimals={false} tick={tick} />
            <Tooltip contentStyle={tooltip} labelFormatter={(label, items) => items?.[0]?.payload?.range ?? label} />
            <Bar dataKey="sample_count" name="Inspections" fill="var(--accent)" isAnimationActive={false} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <DataTable columns={['Defect score range', 'Inspections']}
        rows={data.map((bucket) => [bucket.range, integer.format(bucket.sample_count)])} />
    </section>
  )
}

function LatencyChart({ latency }) {
  return (
    <section className="dashboard-panel dashboard-chart" aria-labelledby="analytics-latency">
      <h2 id="analytics-latency">Inference latency</h2>
      <p>Mean {formatMs(latency.mean_inference_ms)} · Median {formatMs(latency.p50_inference_ms)} · 95th percentile {formatMs(latency.p95_inference_ms)}</p>
      <div className="dashboard-chart__plot">
        <ResponsiveContainer width="100%" height="100%" minWidth={0}>
          <LineChart data={latency.daily}>
            <CartesianGrid stroke="var(--border)" vertical={false} />
            <XAxis dataKey="date_utc" tickFormatter={formatDay} tick={tick} />
            <YAxis width={62} tick={tick} unit=" ms" />
            <Tooltip contentStyle={tooltip} labelFormatter={formatDay} formatter={formatMs} />
            <Legend />
            <Line dataKey="p50_inference_ms" name="Median" stroke="var(--accent)" strokeWidth={2} isAnimationActive={false} />
            <Line dataKey="p95_inference_ms" name="95th percentile" stroke="var(--warning)" strokeWidth={2} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <DataTable columns={['UTC date', 'Inspections', 'Mean', 'Median', '95th percentile']}
        rows={latency.daily.map((point) => [
          point.date_utc, integer.format(point.sample_count), formatMs(point.mean_inference_ms),
          formatMs(point.p50_inference_ms), formatMs(point.p95_inference_ms),
        ])} />
    </section>
  )
}

function AnalyticsResults({ data }) {
  const { distribution, trends, latency } = data
  if (!distribution.sample_count) return <p className="dashboard-panel" role="status">No saved inspections match these filters.</p>
  const metrics = [
    ['Saved inspections', integer.format(distribution.sample_count)],
    ['Observed defect rate', formatRate(distribution.observed_defect_rate)],
    ['Confirmed by review', integer.format(distribution.verified_count)],
    ['Verified coverage', formatRate(distribution.verified_coverage)],
  ]
  return (
    <>
      <dl className="dashboard-metrics" aria-label="Analytics metrics">
        {metrics.map(([label, value]) => (
          <div className="dashboard-panel metric" key={label}><dt>{label}</dt><dd>{value}</dd></div>
        ))}
      </dl>
      <p>Observed defect rate counts model predictions. Verified coverage is the share of inspections whose latest review confirms either class.</p>
      <div className="dashboard-charts">
        <TrendChart daily={trends.daily} />
        <ScoreChart buckets={distribution.score_buckets} />
      </div>
      <LatencyChart latency={latency} />
    </>
  )
}

export default function Analytics() {
  const [filters, setFilters] = useState({})
  const [request, setRequest] = useState({ status: 'loading' })

  function load(nextFilters) {
    setRequest({ status: 'loading' })
    setFilters({ ...nextFilters })
  }

  useEffect(() => {
    const controller = new AbortController()
    getInspectionAnalytics(filters, controller.signal).then((data) => {
      if (!controller.signal.aborted) setRequest({ status: 'ready', data })
    }).catch(() => {
      if (!controller.signal.aborted) {
        controller.abort()
        setRequest({ status: 'error' })
      }
    })
    return () => controller.abort()
  }, [filters])

  return (
    <div className="dashboard analytics">
      <h1>Analytics</h1>
      <Filters onLoad={load} />
      {request.status === 'loading' && <p className="dashboard-panel" role="status">Loading inspection analytics…</p>}
      {request.status === 'error' && (
        <section className="dashboard-panel dashboard-state">
          <p role="alert">Inspection analytics are unavailable. Check the API connection and try again.</p>
          <button className="button" type="button" onClick={() => load(filters)}>Retry</button>
        </section>
      )}
      {request.status === 'ready' && <AnalyticsResults data={request.data} />}
    </div>
  )
}
