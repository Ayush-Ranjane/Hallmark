import { Download, FileImage, Files, X } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import SampleImagePicker from '../components/SampleImagePicker.jsx'
import { predictBatch } from '../services/api.js'
import { downloadBatchCsv } from '../utils/batchCsv.js'
import { imageFileError, imageTypes, readableSize } from '../utils/inspectionFiles.js'
import '../styles/inspection.css'
import '../styles/batch-inspection.css'

const scoreFormat = new Intl.NumberFormat('en', { style: 'percent', maximumFractionDigits: 2 })
const batchStatuses = {
  completed: 'Batch complete',
  partial_failure: 'Batch complete with errors',
  failed: 'All inspections failed',
}

function QueueThumbnail({ item }) {
  const [source, setSource] = useState(null)
  const [unavailable, setUnavailable] = useState(false)
  useEffect(() => {
    if (item.error) return
    const url = URL.createObjectURL(item.file)
    setSource(url)
    return () => URL.revokeObjectURL(url)
  }, [item])

  return (
    <span className="batch-thumbnail" aria-hidden="true">
      {source && !unavailable
        ? <img src={source} alt="" onError={() => setUnavailable(true)} />
        : <FileImage size={18} />}
    </span>
  )
}

function BatchOutcome({ result }) {
  const defective = result.results.filter((item) => item.prediction?.predicted_class === 1).length
  const nonDefective = result.success_count - defective
  const distribution = result.success_count ? defective / result.success_count * 100 : 0

  return (
    <div className="batch-outcome">
      <h3>{batchStatuses[result.status]}</h3>
      <dl className="batch-totals">
        <div><dt>Submitted</dt><dd>{result.total_images}</dd></div>
        <div><dt>Succeeded</dt><dd>{result.success_count}</dd></div>
        <div><dt>Failed</dt><dd>{result.failure_count}</dd></div>
      </dl>
      {result.success_count > 0 && (
        <div className="batch-distribution">
          <div className="batch-distribution__bar" aria-hidden="true">
            <span style={{ width: distribution + '%' }} />
          </div>
          <p><span data-batch-tone="defective">{defective} defective</span><span data-batch-tone="clear">{nonDefective} non-defective</span></p>
        </div>
      )}
      <ol className="batch-results">
        {result.results.map((item) => (
          <li key={item.input_index}>
            <div><strong>{item.filename}</strong></div>
            {item.status === 'success' ? (
              <p>
                <span data-batch-tone={item.prediction.predicted_class === 1 ? 'defective' : 'clear'}>
                  {item.prediction.label}
                </span>
                {' · '}{scoreFormat.format(item.prediction.defect_probability)} defect score
              </p>
            ) : (
              <p data-batch-tone="defective">{item.error.message}</p>
            )}
          </li>
        ))}
      </ol>
      <button className="button" type="button" onClick={() => downloadBatchCsv(result)}>
        <Download size={16} aria-hidden="true" /> Download batch CSV
      </button>
    </div>
  )
}

export default function BatchInspection() {
  const [queue, setQueue] = useState([])
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  const [sampleLoading, setSampleLoading] = useState(false)
  const busy = pending || sampleLoading
  const input = useRef(null)
  const request = useRef(null)
  const nextItem = useRef(0)
  const readyCount = queue.filter((item) => !item.error).length

  useEffect(() => () => request.current?.abort(), [])

  function addFiles(files) {
    if (request.current || !files.length) return
    const added = files.map((file) => ({ id: ++nextItem.current, file, error: imageFileError(file) }))
    setQueue((current) => [...current, ...added])
  }

  async function submit(event) {
    event.preventDefault()
    if (!readyCount || sampleLoading || request.current) return

    const controller = new AbortController()
    request.current = controller
    setPending(true)
    setResult(null)
    setError('')
    try {
      const files = queue.filter((item) => !item.error).map((item) => item.file)
      const prediction = await predictBatch(files, controller.signal)
      if (!controller.signal.aborted) setResult(prediction)
    } catch (failure) {
      if (!controller.signal.aborted) {
        setError(failure.response?.data?.error?.message || 'Hallmark could not confirm the batch. Check the API connection.')
      }
    } finally {
      request.current = null
      if (!controller.signal.aborted) setPending(false)
    }
  }

  return (
    <div className="inspection-page">
      <header>
        <h1>Batch inspection</h1>
        <p>Submit multiple steel surface images and review each outcome in order.</p>
      </header>
      <div className="inspection-panels batch-panels">
        <section className="inspection-panel" aria-labelledby="batch-queue-heading">
          <h2 id="batch-queue-heading">Image queue</h2>
          <form onSubmit={submit}>
            <div
              className="inspection-dropzone"
              onDragOver={(event) => {
                event.preventDefault()
                event.dataTransfer.dropEffect = busy ? 'none' : 'copy'
              }}
              onDrop={(event) => {
                event.preventDefault()
                if (!busy) addFiles(Array.from(event.dataTransfer.files))
              }}
            >
              <Files size={26} aria-hidden="true" />
              <p>Drop JPEG or PNG images here</p>
              <button className="button" type="button" disabled={busy} onClick={() => input.current.click()}>
                Add images
              </button>
              <input
                ref={input}
                hidden
                type="file"
                accept={imageTypes}
                multiple
                disabled={busy}
                onChange={(event) => {
                  addFiles(Array.from(event.target.files))
                  event.target.value = ''
                }}
              />
            </div>
            <SampleImagePicker multiple disabled={pending} loading={sampleLoading} onLoading={setSampleLoading} onSelect={addFiles} />
            {queue.length > 0 && (
              <ul className="batch-queue">
                {queue.map((item) => (
                  <li key={item.id}>
                    <QueueThumbnail item={item} />
                    <div>
                      <strong>{item.file.name}</strong>
                      {item.error
                        ? <p data-batch-tone="defective">{item.error}</p>
                        : <p>{readableSize(item.file.size)} · Ready to submit</p>}
                    </div>
                    <button
                      className="icon-button"
                      type="button"
                      disabled={busy}
                      aria-label={'Remove ' + item.file.name}
                      onClick={() => setQueue((current) => current.filter(({ id }) => id !== item.id))}
                    >
                      <X size={16} aria-hidden="true" />
                    </button>
                  </li>
                ))}
              </ul>
            )}
            <div className="inspection-actions">
              <button className="button button--accent" type="submit" disabled={!readyCount || busy}>
                {pending ? 'Running batch…' : readyCount ? 'Inspect ' + readyCount + ' ' + (readyCount === 1 ? 'image' : 'images') : 'Run batch'}
              </button>
              {queue.length > 0 && <button className="button" type="button" disabled={busy} onClick={() => setQueue([])}>Clear queue</button>}
            </div>
          </form>
        </section>
        <section className="inspection-panel" aria-labelledby="batch-results-heading">
          <h2 id="batch-results-heading">Batch results</h2>
          {pending && <div className="batch-progress" role="status">
            <p>Processing the submitted images…</p>
            <progress aria-label="Batch inspection in progress" />
          </div>}
          {error && <p className="inspection-error" role="alert">{error}</p>}
          {result && <BatchOutcome result={result} />}
          {!pending && !error && !result && <p>Run a batch to see individual predictions and errors.</p>}
        </section>
      </div>
    </div>
  )
}
