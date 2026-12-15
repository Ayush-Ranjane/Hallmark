import { useEffect, useRef, useState } from 'react'

import { submitInspectionReview } from '../services/api.js'

const reviewLabels = {
  confirmed_defective: 'Confirmed defective',
  confirmed_non_defective: 'Confirmed non-defective',
  uncertain: 'Uncertain',
}

export default function InspectionReview({ id, initialReview, timestamp }) {
  const [review, setReview] = useState(initialReview)
  const [status, setStatus] = useState('idle')
  const request = useRef(null)
  useEffect(() => () => request.current?.abort(), [])

  async function save(event) {
    event.preventDefault()
    if (request.current) return
    const form = event.currentTarget
    const values = new FormData(form)
    const controller = new AbortController()
    request.current = controller
    setStatus('saving')
    try {
      const saved = await submitInspectionReview(id, {
        status: values.get('status'),
        notes: values.get('notes').trim() || null,
      }, controller.signal)
      if (controller.signal.aborted) return
      setReview(saved)
      form.reset()
      setStatus('saved')
    } catch (error) {
      if (controller.signal.aborted) return
      const code = error.response?.status
      setStatus(code === 400 || code === 422 ? 'invalid' : 'unknown')
    } finally {
      request.current = null
    }
  }

  return (
    <section className="history-panel detail-panel" aria-labelledby="review-heading">
      <h2 id="review-heading">Latest human review</h2>
      {review ? (
        <>
          <p>{reviewLabels[review.status]}</p>
          <time dateTime={review.created_at}>{timestamp.format(new Date(review.created_at))} UTC</time>
          {review.notes && <p className="detail-review-notes">{review.notes}</p>}
        </>
      ) : <p>No review has been saved.</p>}
      <form className="detail-review-form" aria-label="Record a human review" onSubmit={save}>
        <fieldset disabled={status === 'saving'}>
          <legend>Record a human review</legend>
          <label>Outcome
            <select name="status" defaultValue="" required>
              <option value="" disabled>Select an outcome</option>
              {Object.entries(reviewLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>
          <label>Notes (optional, up to 1,000 characters)
            <textarea name="notes" rows={3} maxLength={1000} />
          </label>
          <button className="button button--accent" type="submit">Save review</button>
        </fieldset>
        {status === 'saving' && <p role="status">Saving review…</p>}
        {status === 'saved' && <p role="status">Review saved.</p>}
        {status === 'invalid' && <p role="alert">The API rejected this review. Check the outcome and notes.</p>}
        {status === 'unknown' && <p role="alert">The save could not be confirmed. Reload the inspection to check the latest review before submitting again.</p>}
      </form>
    </section>
  )
}
