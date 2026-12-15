import { useEffect, useId, useRef, useState } from 'react'

import { sampleImages } from '../data/sampleImages.js'

function sampleUrl(name) {
  return import.meta.env.BASE_URL + 'sample_img/' + encodeURIComponent(name)
}

async function loadSample(name, signal) {
  const response = await fetch(sampleUrl(name), { signal })
  if (!response.ok) throw new Error('Sample request failed')
  const blob = await response.blob()
  if (!blob.type.startsWith('image/') || !blob.size) throw new Error('Sample image unavailable')
  return new File([blob], name, { type: blob.type })
}

export default function SampleImagePicker({ multiple = false, disabled, loading, onLoading, onSelect }) {
  const group = useId()
  const request = useRef(null)
  const [selected, setSelected] = useState([])
  const [error, setError] = useState('')
  useEffect(() => () => {
    request.current?.abort()
    request.current = null
  }, [])

  async function useSamples() {
    if (disabled || request.current || !selected.length) return
    const controller = new AbortController()
    request.current = controller
    onLoading(true)
    setError('')
    try {
      const files = await Promise.all(sampleImages.filter((name) => selected.includes(name))
        .map((name) => loadSample(name, controller.signal)))
      if (!controller.signal.aborted) {
        onSelect(files)
        setSelected([])
      }
    } catch {
      if (!controller.signal.aborted) {
        setError('Could not load the selected samples. Try again or choose a local image.')
        controller.abort()
      }
    } finally {
      if (request.current === controller) {
        request.current = null
        onLoading(false)
      }
    }
  }

  return (
    <details className="inspection-samples">
      <summary>Test with sample images</summary>
      <fieldset disabled={disabled || loading}>
        <legend>{multiple ? 'Choose samples to add to the queue' : 'Choose one sample to preview'}</legend>
        <div className="inspection-sample-grid">
          {sampleImages.map((name) => (
            <label key={name}>
              <img src={sampleUrl(name)} alt="" loading="lazy" decoding="async" />
              <span>
                <input
                  type={multiple ? 'checkbox' : 'radio'}
                  name={group}
                  checked={selected.includes(name)}
                  onChange={(event) => {
                    const checked = event.currentTarget.checked
                    setSelected((current) => {
                      if (!multiple) return [name]
                      return checked ? [...current, name] : current.filter((item) => item !== name)
                    })
                  }}
                />
                {name}
              </span>
            </label>
          ))}
        </div>
        <div className="inspection-actions">
          <button className="button" type="button" disabled={!selected.length} onClick={useSamples}>
            {multiple ? 'Add selected samples' : 'Use selected sample'}
          </button>
          {multiple && (
            <button className="button" type="button" onClick={() => setSelected(
              selected.length === sampleImages.length ? [] : sampleImages,
            )}>{selected.length === sampleImages.length ? 'Deselect all' : 'Select all'}</button>
          )}
        </div>
      </fieldset>
      {loading && <p role="status">Loading sample images…</p>}
      {error && <p className="inspection-error" role="alert">{error}</p>}
    </details>
  )
}
