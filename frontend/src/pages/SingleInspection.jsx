import { CircleAlert, CircleCheck, ImageUp } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'

import SampleImagePicker from '../components/SampleImagePicker.jsx'
import { predictImage } from '../services/api.js'
import { imageFileError, imageTypes, readableSize } from '../utils/inspectionFiles.js'
import '../styles/inspection.css'

const formatPercent = new Intl.NumberFormat('en', { style: 'percent', minimumFractionDigits: 2, maximumFractionDigits: 2 })
const formatNumber = new Intl.NumberFormat('en', { maximumFractionDigits: 2 })

function ImagePreview({ file }) {
  const [source, setSource] = useState(null)
  const [dimensions, setDimensions] = useState(null)
  const [previewFailed, setPreviewFailed] = useState(false)

  useEffect(() => {
    const url = URL.createObjectURL(file)
    setSource(url)
    return () => URL.revokeObjectURL(url)
  }, [file])

  return (
    <figure className="inspection-preview">
      {source && !previewFailed && (
        <img
          src={source}
          alt={`Preview of ${file.name}`}
          onLoad={(event) => setDimensions([event.currentTarget.naturalWidth, event.currentTarget.naturalHeight])}
          onError={() => setPreviewFailed(true)}
        />
      )}
      {previewFailed && <p className="inspection-preview__unavailable">Preview unavailable. The server can still validate the file.</p>}
      <figcaption>
        <strong>{file.name}</strong>
        <span>{dimensions ? `${dimensions[0]} × ${dimensions[1]} px · ` : ''}{readableSize(file.size)}</span>
      </figcaption>
    </figure>
  )
}

function PredictionResult({ result }) {
  const defective = result.predicted_class === 1
  const Icon = defective ? CircleAlert : CircleCheck
  return (
    <div className="inspection-prediction" role="status">
      <strong className="inspection-prediction__label" data-defective={defective}>
        <Icon size={24} aria-hidden="true" /> {result.label}
      </strong>
      <dl className="inspection-result-list">
        <div><dt>Defect score</dt><dd>{formatPercent.format(result.defect_probability)}</dd></div>
        <div><dt>Decision threshold</dt><dd>{result.threshold}</dd></div>
        <div><dt>Inference time</dt><dd>{formatNumber.format(result.inference_time_ms)} ms</dd></div>
        <div><dt>Model version</dt><dd>{result.model_version}</dd></div>
        {result.inspection_id && <div><dt>Saved inspection ID</dt><dd className="inspection-id">{result.inspection_id}</dd></div>}
      </dl>
    </div>
  )
}

export default function SingleInspection() {
  const [selection, setSelection] = useState(null)
  const [error, setError] = useState('')
  const [result, setResult] = useState(null)
  const [pending, setPending] = useState(false)
  const [sampleLoading, setSampleLoading] = useState(false)
  const busy = pending || sampleLoading
  const input = useRef(null)
  const request = useRef(null)
  const selectionNumber = useRef(0)

  useEffect(() => () => request.current?.abort(), [])

  function select(files) {
    if (request.current || !files.length) return
    setResult(null)
    const file = files[0]
    if (files.length !== 1 || imageFileError(file)) {
      setSelection(null)
      setError('Choose one non-empty JPEG or PNG image.')
      return
    }
    setError('')
    setSelection({ file, number: ++selectionNumber.current })
  }

  function clear() {
    setSelection(null)
    setResult(null)
    setError('')
  }

  async function submit(event) {
    event.preventDefault()
    if (!selection || sampleLoading || request.current) return
    const controller = new AbortController()
    request.current = controller
    setPending(true)
    setError('')
    setResult(null)
    try {
      const prediction = await predictImage(selection.file, controller.signal)
      if (!controller.signal.aborted) setResult(prediction)
    } catch (failure) {
      if (!controller.signal.aborted) {
        setError(failure.response?.data?.error?.message || 'Hallmark could not confirm the inspection. Check the API connection.')
      }
    } finally {
      request.current = null
      if (!controller.signal.aborted) setPending(false)
    }
  }

  return (
    <div className="inspection-page">
      <header>
        <h1>Single inspection</h1>
        <p>Upload one steel surface image to receive a classification.</p>
      </header>
      <div className="inspection-panels">
        <section className="inspection-panel" aria-labelledby="upload-heading">
          <h2 id="upload-heading">Source image</h2>
          <form onSubmit={submit}>
            <div
              className="inspection-dropzone"
              onDragOver={(event) => {
                event.preventDefault()
                event.dataTransfer.dropEffect = busy ? 'none' : 'copy'
              }}
              onDrop={(event) => {
                event.preventDefault()
                if (!busy) select(Array.from(event.dataTransfer.files))
              }}
            >
              <ImageUp size={28} aria-hidden="true" />
              <p>Drop a JPEG or PNG here</p>
              <button type="button" className="button" disabled={busy} onClick={() => input.current.click()}>
                {selection ? 'Replace image' : 'Choose image'}
              </button>
              <input
                ref={input}
                hidden
                type="file"
                accept={imageTypes}
                disabled={busy}
                onChange={(event) => {
                  select(Array.from(event.target.files))
                  event.target.value = ''
                }}
              />
            </div>
            <SampleImagePicker disabled={pending} loading={sampleLoading} onLoading={setSampleLoading} onSelect={select} />
            {selection && <ImagePreview key={selection.number} file={selection.file} />}
            <div className="inspection-actions">
              <button className="button button--accent" type="submit" disabled={!selection || busy}>
                {pending ? 'Inspecting…' : 'Inspect image'}
              </button>
              {selection && <button className="button" type="button" disabled={busy} onClick={clear}>Clear</button>}
            </div>
          </form>
        </section>

        <section className="inspection-panel" aria-labelledby="prediction-heading">
          <h2 id="prediction-heading">Prediction</h2>
          {pending && <p role="status">Running inspection…</p>}
          {error && <p className="inspection-error" role="alert">{error}</p>}
          {result && <PredictionResult result={result} />}
          {!pending && !error && !result && <p>Submit an image to see its classification and score.</p>}
        </section>
      </div>
    </div>
  )
}
