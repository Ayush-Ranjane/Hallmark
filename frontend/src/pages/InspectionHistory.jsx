import { ChevronLeft, ChevronRight, ImageOff } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useLocation, useSearchParams } from 'react-router-dom'

import { inspectionImageUrl, listInspections } from '../services/api.js'
import { utcDateBounds } from '../utils/dateFilters.js'
import '../styles/history.css'

const pageSizes = [10, 25, 50, 100]
const percent = new Intl.NumberFormat('en', { style: 'percent', maximumFractionDigits: 2 })
const number = new Intl.NumberFormat('en', { maximumFractionDigits: 1 })
const timestamp = new Intl.DateTimeFormat('en', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'UTC' })

function positiveInteger(value, fallback, maximum = Number.MAX_SAFE_INTEGER) {
  const parsed = Number(value)
  return Number.isSafeInteger(parsed) && parsed >= 1 && parsed <= maximum ? parsed : fallback
}

function dateValue(value) {
  if (!value || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return ''
  const date = new Date(`${value}T00:00:00Z`)
  return Number.isNaN(date.valueOf()) || date.toISOString().slice(0, 10) !== value ? '' : value
}

function readFilters(params) {
  const prediction = params.get('predicted_class')
  return {
    q: (params.get('q') || '').trim().slice(0, 255),
    predicted_class: prediction === '0' || prediction === '1' ? prediction : '',
    model_version: (params.get('model_version') || '').trim(),
    from: dateValue(params.get('from')),
    to: dateValue(params.get('to')),
    sort: params.get('sort') === 'oldest' ? 'oldest' : 'newest',
    page_size: positiveInteger(params.get('page_size'), 25, 100),
    page: positiveInteger(params.get('page'), 1),
  }
}

function HistoryFilters({ values, onApply, onClear }) {
  const [error, setError] = useState('')
  const sizes = Array.from(new Set([...pageSizes, values.page_size])).sort((first, second) => first - second)

  function apply(event) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    if (form.get('from') && form.get('to') && form.get('from') > form.get('to')) {
      setError('Start date must be on or before the end date.')
      return
    }
    setError('')
    const params = new URLSearchParams()
    for (const [key, value] of form) {
      if (value.trim()) params.set(key, value.trim())
    }
    onApply(params)
  }

  return (
    <form className="history-panel history-filters" onSubmit={apply} aria-label="Filter inspections">
      <label className="history-search">Search
        <input name="q" type="search" maxLength={255} placeholder="Filename or inspection ID" defaultValue={values.q} />
      </label>
      <label>Prediction
        <select name="predicted_class" defaultValue={values.predicted_class}>
          <option value="">All predictions</option>
          <option value="1">Defective</option>
          <option value="0">Non-defective</option>
        </select>
      </label>
      <label>Model version
        <input name="model_version" defaultValue={values.model_version} placeholder="All versions" />
      </label>
      <label>Start date (UTC)<input name="from" type="date" defaultValue={values.from} /></label>
      <label>End date (UTC)<input name="to" type="date" defaultValue={values.to} /></label>
      <label>Sort order
        <select name="sort" defaultValue={values.sort}>
          <option value="newest">Newest first</option>
          <option value="oldest">Oldest first</option>
        </select>
      </label>
      <label>Rows per page
        <select name="page_size" defaultValue={values.page_size}>
          {sizes.map((size) => <option key={size} value={size}>{size}</option>)}
        </select>
      </label>
      <div className="history-filter-actions">
        <button className="button button--accent" type="submit">Apply filters</button>
        <button className="button" type="button" onClick={(event) => {
          event.currentTarget.form.reset()
          setError('')
          onClear()
        }}>Clear</button>
      </div>
      {error && <p className="history-filter-error" role="alert">{error}</p>}
    </form>
  )
}

function InspectionThumbnail({ id }) {
  const [unavailable, setUnavailable] = useState(false)
  return (
    <span className="history-thumbnail">
      {unavailable ? (
        <span role="img" aria-label="Original image unavailable"><ImageOff size={17} aria-hidden="true" /></span>
      ) : (
        <img src={inspectionImageUrl(id)} alt="" loading="lazy" referrerPolicy="no-referrer" onError={() => setUnavailable(true)} />
      )}
    </span>
  )
}

function HistoryTable({ items }) {
  const { search } = useLocation()
  return (
    <div className="history-table" role="region" aria-label="Saved inspections table" tabIndex={0}>
      <table>
        <thead>
          <tr>
            {['Image', 'File', 'Inspection ID', 'Prediction', 'Defect score', 'Saved (UTC)', 'Inference', 'Model'].map(
              (label) => <th key={label} scope="col">{label}</th>,
            )}
          </tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <tr key={item.inspection_id}>
              <td><InspectionThumbnail id={item.inspection_id} /></td>
              <th scope="row" className="history-filename">
                <Link to={item.inspection_id + search}>{item.filename}</Link>
              </th>
              <td className="history-id">{item.inspection_id}</td>
              <td><span className="history-label" data-defective={item.predicted_class === 1}>{item.label}</span></td>
              <td>{percent.format(item.defect_probability)}</td>
              <td><time dateTime={item.created_at}>{timestamp.format(new Date(item.created_at))}</time></td>
              <td>{number.format(item.inference_time_ms)} ms</td>
              <td>{item.model_version}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default function InspectionHistory() {
  const [params, setParams] = useSearchParams()
  const [request, setRequest] = useState(null)
  const [retry, setRetry] = useState(0)
  const query = params.toString()
  const { page, ...displayFilters } = readFilters(params)
  const current = request?.query === query && request.retry === retry ? request : { status: 'loading' }

  useEffect(() => {
    const controller = new AbortController()
    const { from, to, ...filters } = readFilters(new URLSearchParams(query))
    listInspections({
      ...filters,
      q: filters.q || undefined,
      predicted_class: filters.predicted_class || undefined,
      model_version: filters.model_version || undefined,
      ...utcDateBounds(from, to),
    }, controller.signal).then((data) => {
      if (!controller.signal.aborted) setRequest({ status: 'success', query, retry, data })
    }).catch(() => {
      if (!controller.signal.aborted) setRequest({ status: 'error', query, retry })
    })
    return () => controller.abort()
  }, [query, retry])

  function goTo(nextPage) {
    const next = new URLSearchParams(params)
    if (nextPage === 1) next.delete('page')
    else next.set('page', nextPage)
    setParams(next)
  }

  const data = current.data
  const lastPage = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1
  return (
    <div className="history-page">
      <header><h1>Inspection history</h1></header>
      <HistoryFilters
        key={JSON.stringify(displayFilters)}
        values={displayFilters}
        onApply={setParams}
        onClear={() => setParams(new URLSearchParams())}
      />
      <section className="history-panel" aria-labelledby="saved-inspections-heading">
        <div className="history-panel__heading">
          <h2 id="saved-inspections-heading">Saved inspections</h2>
          {data && <p role="status">{number.format(data.total)} matching {data.total === 1 ? 'inspection' : 'inspections'}</p>}
        </div>
        {current.status === 'loading' && <p role="status">Loading inspections…</p>}
        {current.status === 'error' && (
          <div className="history-error">
            <p role="alert">Inspection history is unavailable. Check the API connection and try again.</p>
            <button className="button" type="button" onClick={() => setRetry((value) => value + 1)}>Retry</button>
          </div>
        )}
        {data && (data.items.length ? <HistoryTable items={data.items} /> : (
          <p>{data.total ? 'No inspections on this page.' : 'No saved inspections match these filters.'}</p>
        ))}
        {data?.total > 0 && (lastPage > 1 || page > 1) && (
          <nav className="history-pagination" aria-label="Inspection history pages">
            <button className="button" type="button" onClick={() => goTo(Math.min(page - 1, lastPage))} disabled={page === 1}>
              <ChevronLeft size={16} aria-hidden="true" /> Previous
            </button>
            <span>Page {page} of {lastPage}</span>
            <button className="button" type="button" onClick={() => goTo(page + 1)} disabled={page >= lastPage}>
              Next <ChevronRight size={16} aria-hidden="true" />
            </button>
          </nav>
        )}
      </section>
    </div>
  )
}
