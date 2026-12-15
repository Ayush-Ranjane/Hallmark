import { useEffect, useRef, useState } from 'react'

import { generateReport, listReports, reportDownloadUrl } from '../services/api.js'
import { utcDateBounds } from '../utils/dateFilters.js'
import '../styles/history.css'
import '../styles/reports.css'

const timestamp = new Intl.DateTimeFormat('en', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'UTC' })
const integer = new Intl.NumberFormat('en')

function predictionLabel(value) {
  if (value === 1) return 'Defective'
  if (value === 0) return 'Non-defective'
  return 'All predictions'
}

function reportDates({ start, end }) {
  const lastDay = end ? new Date(new Date(end).getTime() - 1).toISOString().slice(0, 10) : null
  if (start && lastDay) return start.slice(0, 10) + ' to ' + lastDay
  if (start) return 'From ' + start.slice(0, 10)
  if (lastDay) return 'Through ' + lastDay
  return 'All dates'
}

function DownloadLink({ report }) {
  return <a href={reportDownloadUrl(report.report_id)} className="button">Download {report.format.toUpperCase()}</a>
}

function ReportForm({ onGenerated }) {
  const [state, setState] = useState({ status: 'idle' })
  const request = useRef(null)
  useEffect(() => () => request.current?.abort(), [])

  async function generate(event) {
    event.preventDefault()
    if (request.current) return
    const values = new FormData(event.currentTarget)
    const start = values.get('start')
    const end = values.get('end')
    if (start && end && start > end) {
      setState({ status: 'error', message: 'Start date must be on or before the end date.' })
      return
    }
    const modelVersion = values.get('model_version').trim()
    const predictedClass = values.get('predicted_class')
    const controller = new AbortController()
    request.current = controller
    setState({ status: 'loading' })
    try {
      const report = await generateReport({
        format: values.get('format'),
        filters: {
          ...utcDateBounds(start, end),
          model_version: modelVersion || undefined,
          predicted_class: predictedClass === '' ? undefined : Number(predictedClass),
        },
      }, controller.signal)
      if (controller.signal.aborted) return
      setState({ status: 'ready', report })
      onGenerated()
    } catch (error) {
      if (controller.signal.aborted) return
      const code = error.response?.data?.error?.code
      const messages = {
        NO_MATCHING_INSPECTIONS: 'No inspections match these filters. Broaden the filters and try again.',
        REPORT_ROW_LIMIT: 'Too many inspections match. Narrow the filters and try again.',
      }
      setState({
        status: 'error',
        message: messages[code] ?? 'Report generation could not be confirmed. Check report history before submitting again.',
      })
    } finally {
      request.current = null
    }
  }

  return (
    <form className="history-panel report-form" aria-labelledby="generate-report-heading" onSubmit={generate}>
      <h2 id="generate-report-heading">Generate an inspection report</h2>
      <fieldset className="history-filters" disabled={state.status === 'loading'}>
        <legend>Report options</legend>
        <label>Format
          <select name="format" defaultValue="pdf">
            <option value="pdf">PDF</option><option value="csv">CSV</option>
          </select>
        </label>
        <label>Prediction
          <select name="predicted_class" defaultValue="">
            <option value="">All predictions</option>
            <option value="1">Defective</option><option value="0">Non-defective</option>
          </select>
        </label>
        <label>Model version<input name="model_version" placeholder="All versions" /></label>
        <label>Start date (UTC)<input name="start" type="date" /></label>
        <label>End date (UTC)<input name="end" type="date" /></label>
        <div className="history-filter-actions">
          <button className="button button--accent" type="submit">Generate report</button>
          <button className="button" type="reset" onClick={() => setState({ status: 'idle' })}>Clear</button>
        </div>
      </fieldset>
      {state.status === 'loading' && <p role="status">Generating report…</p>}
      {state.status === 'error' && <p className="history-filter-error" role="alert">{state.message}</p>}
      {state.status === 'ready' && (
        <div className="report-actions">
          <p role="status">Report ready. {integer.format(state.report.row_count)} inspection rows.</p>
          <DownloadLink report={state.report} />
        </div>
      )}
    </form>
  )
}

function ReportTable({ items }) {
  return (
    <div className="history-table" role="region" tabIndex={0} aria-label="Saved reports table">
      <table>
        <thead>
          <tr>{['Created (UTC)', 'Format', 'Inspections', 'Date filter (UTC)', 'Prediction filter', 'Model filter', 'File'].map(
            (label) => <th key={label} scope="col">{label}</th>,
          )}</tr>
        </thead>
        <tbody>{items.map((report) => (
          <tr key={report.report_id}>
            <th scope="row"><time dateTime={report.created_at}>{timestamp.format(new Date(report.created_at))}</time></th>
            <td>{report.format.toUpperCase()}</td>
            <td>{integer.format(report.row_count)}</td>
            <td>{reportDates(report.filters)}</td>
            <td>{predictionLabel(report.filters.predicted_class)}</td>
            <td>{report.filters.model_version ?? 'All versions'}</td>
            <td><DownloadLink report={report} /></td>
          </tr>
        ))}</tbody>
      </table>
    </div>
  )
}

export default function Reports() {
  const [query, setQuery] = useState({ page: 1 })
  const [history, setHistory] = useState(null)
  const current = history?.query === query ? history : { status: 'loading' }

  useEffect(() => {
    const controller = new AbortController()
    listReports(query.page, controller.signal).then((data) => {
      if (!controller.signal.aborted) setHistory({ status: 'ready', query, data })
    }).catch(() => {
      if (!controller.signal.aborted) setHistory({ status: 'error', query })
    })
    return () => controller.abort()
  }, [query])

  const data = current.data
  const lastPage = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1
  return (
    <div className="history-page reports-page">
      <h1>Reports</h1>
      <ReportForm onGenerated={() => setQuery({ page: 1 })} />
      <section className="history-panel" aria-labelledby="report-history-heading">
        <div className="history-panel__heading">
          <h2 id="report-history-heading">Report history</h2>
          <button className="button" type="button" disabled={current.status === 'loading'} onClick={() => setQuery({ page: query.page })}>Refresh history</button>
        </div>
        {current.status === 'loading' && <p role="status">Loading report history…</p>}
        {current.status === 'error' && <p role="alert">Report history is unavailable. Check the API connection and refresh history.</p>}
        {data && (data.items.length ? <ReportTable items={data.items} /> : <p>No reports on this page.</p>)}
        {data && (lastPage > 1 || query.page > 1) && (
          <nav className="history-pagination" aria-label="Report history pages">
            <button className="button" type="button" disabled={query.page === 1} onClick={() => setQuery({ page: Math.min(query.page - 1, lastPage) })}>Previous</button>
            <span>Page {query.page} of {lastPage}</span>
            <button className="button" type="button" disabled={query.page >= lastPage} onClick={() => setQuery({ page: query.page + 1 })}>Next</button>
          </nav>
        )}
      </section>
    </div>
  )
}
