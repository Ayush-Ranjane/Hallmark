import { useEffect, useRef, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'

import { explainInspection, getInspection, inspectionHeatmapUrl, inspectionImageUrl } from '../services/api.js'
import InspectionReview from '../components/InspectionReview.jsx'
import '../styles/history.css'
import '../styles/inspection-detail.css'

const percent = new Intl.NumberFormat('en', { style: 'percent', maximumFractionDigits: 2 })
const number = new Intl.NumberFormat('en', { maximumFractionDigits: 2 })
const timestamp = new Intl.DateTimeFormat('en', { dateStyle: 'medium', timeStyle: 'short', timeZone: 'UTC' })

function SavedImage({ src, alt, fallback }) {
  const [failed, setFailed] = useState(false)
  return src && !failed ? (
    <img className="detail-image" src={src} alt={alt} referrerPolicy="no-referrer" onError={() => setFailed(true)} />
  ) : <p className="detail-image-placeholder">{fallback}</p>
}

function Heatmap({ inspection }) {
  const id = inspection.inspection_id
  const [version, setVersion] = useState(inspection.explanation_available ? inspection.explanation_version : null)
  const [status, setStatus] = useState('idle')
  const request = useRef(null)
  useEffect(() => () => request.current?.abort(), [])

  async function generate() {
    if (request.current) return
    const controller = new AbortController()
    request.current = controller
    setStatus('loading')
    try {
      const result = await explainInspection(id, controller.signal)
      setVersion(result.explanation_version)
      setStatus('idle')
    } catch (error) {
      if (!controller.signal.aborted) setStatus(error.response?.status === 429 ? 'busy' : 'error')
    } finally {
      request.current = null
    }
  }

  return (
    <section className="history-panel detail-panel" aria-labelledby="heatmap-heading">
      <h2 id="heatmap-heading">Grad-CAM</h2>
      <p>Highlighted regions contributed to the model’s predicted class.</p>
      {version ? (
        <>
          <SavedImage src={inspectionHeatmapUrl(id)} alt="Grad-CAM overlay for this inspection" fallback="The saved Grad-CAM image could not be loaded." />
          <p>Explanation version {version}</p>
        </>
      ) : (
        <>
          {status === 'loading' && <p role="status">Generating Grad-CAM…</p>}
          {status === 'error' && <p role="alert">Grad-CAM generation failed. Try again.</p>}
          {status === 'busy' && <p role="alert">The explanation service is busy. Try again shortly.</p>}
          {inspection.image_available ? (
            <button className="button" type="button" disabled={status === 'loading'} onClick={generate}>Generate Grad-CAM</button>
          ) : <p>Grad-CAM generation requires the retained original image.</p>}
        </>
      )}
    </section>
  )
}

function InspectionRecord({ inspection }) {
  const fields = [
    ['Inspection ID', inspection.inspection_id],
    ['Batch ID', inspection.batch_id ?? 'Single inspection'],
    ['Prediction', <span className="history-label" data-defective={inspection.predicted_class === 1}>{inspection.label}</span>],
    ['Defect score', percent.format(inspection.defect_probability)],
    ['Decision threshold', percent.format(inspection.threshold)],
    ['Model version', inspection.model_version],
    ['Saved (UTC)', <time dateTime={inspection.created_at}>{timestamp.format(new Date(inspection.created_at))}</time>],
    ['Inference time', number.format(inspection.inference_time_ms) + ' ms'],
    ['Image dimensions', inspection.width + ' × ' + inspection.height + ' px'],
    ['Image size', number.format(inspection.size_bytes) + ' bytes'],
    ['Media type', inspection.media_type],
  ]

  return (
    <>
      <h1 className="detail-filename">{inspection.filename}</h1>
      <section className="history-panel detail-panel" aria-labelledby="record-heading">
        <h2 id="record-heading">Saved prediction</h2>
        <dl className="detail-metadata">
          {fields.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
        </dl>
      </section>
      <div className="detail-images">
        <section className="history-panel detail-panel" aria-labelledby="original-heading">
          <h2 id="original-heading">Original image</h2>
          <SavedImage
            src={inspection.image_available ? inspectionImageUrl(inspection.inspection_id) : null}
            alt={'Original image for ' + inspection.filename}
            fallback="The retained original image is unavailable."
          />
        </section>
        <Heatmap inspection={inspection} />
      </div>
      <InspectionReview id={inspection.inspection_id} initialReview={inspection.current_review} timestamp={timestamp} />
    </>
  )
}

function DetailContent({ id }) {
  const [request, setRequest] = useState({ status: 'loading' })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    getInspection(id, controller.signal).then((inspection) => {
      if (!controller.signal.aborted) setRequest({ status: 'ready', inspection })
    }).catch((error) => {
      if (controller.signal.aborted) return
      const status = error.response?.status
      setRequest({ status: status === 404 || status === 422 ? 'missing' : 'error' })
    })
    return () => controller.abort()
  }, [id, attempt])

  if (request.status === 'ready') return <InspectionRecord inspection={request.inspection} />
  return (
    <section className="history-panel detail-panel">
      <h1>Inspection details</h1>
      {request.status === 'loading' && <p role="status">Loading saved inspection…</p>}
      {request.status === 'missing' && <p>Inspection not found. Check the ID or return to inspection history.</p>}
      {request.status === 'error' && (
        <>
          <p role="alert">Inspection details are unavailable. Check the API connection and try again.</p>
          <button className="button" type="button" onClick={() => {
            setRequest({ status: 'loading' })
            setAttempt((value) => value + 1)
          }}>Retry</button>
        </>
      )}
    </section>
  )
}

export default function InspectionDetail() {
  const { inspectionId } = useParams()
  const { search } = useLocation()
  return (
    <div className="history-page detail-page">
      <Link to={'/history' + search}>← Back to inspection history</Link>
      <DetailContent key={inspectionId} id={inspectionId} />
    </div>
  )
}
