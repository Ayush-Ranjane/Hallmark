import { ArrowRight } from 'lucide-react'
import { Link } from 'react-router-dom'

import { model } from '../data/modelEvaluation.js'

const steps = [
  ['Upload', 'Select a JPEG or PNG of a steel surface.'],
  ['Validate', 'The server checks the format, file size, decoded pixels, and image integrity.'],
  ['Convert to RGB', 'The decoded image is converted to three RGB channels.'],
  ['Resize and normalize', `The image is resized to ${model.dimensions} pixels and normalized with the model’s training settings.`],
  ['Run the classifier', `${model.name} produces a single logit for the image.`],
  ['Compute the defect score', 'A sigmoid maps the logit to a value between 0 and 1.'],
  ['Apply the threshold', `Scores at or above ${model.threshold} are classified as Defective.`],
  ['Save the result', 'Hallmark stores the original image and prediction so the inspection can be reviewed later.'],
]

export default function HowItWorks() {
  return (
    <div className="public-page">
      <header className="public-page__lead">
        <h1>How it works</h1>
        <p>Follow a steel image from upload to a saved inspection.</p>
      </header>

      <section aria-labelledby="pipeline-heading">
        <h2 id="pipeline-heading">Inspection pipeline</h2>
        <ol className="pipeline-list" role="list">
          {steps.map(([title, explanation]) => (
            <li className="public-card" key={title}>
              <h3>{title}</h3>
              <p>{explanation}</p>
            </li>
          ))}
        </ol>
      </section>

      <div className="public-detail-grid">
        <section className="public-card">
          <h2>Interpreting the score</h2>
          <p>The defect score ranks how strongly the model favors the defective class. It has not been calibrated as a real-world probability. The fixed threshold was selected on validation data using a 5:1 cost ratio for missed defects versus false alarms.</p>
        </section>
        <section className="public-card">
          <h2>Batch inspections</h2>
          <p>The backend checks and processes uploads in small groups. The response keeps the original upload order, with an individual result or error for each file.</p>
        </section>
        <section className="public-card">
          <h2>Grad-CAM explanations</h2>
          <p>An optional heatmap shows image regions that supported the selected class. Use it to guide review. The heatmap gives an approximate region of influence and cannot delineate defects.</p>
        </section>
      </div>
      <Link className="button button--accent" to="/inspection">
        Open workspace <ArrowRight size={17} aria-hidden="true" />
      </Link>
    </div>
  )
}
