import { Activity, ArrowRight, Files, ScanLine, ScrollText } from 'lucide-react'
import { Link } from 'react-router-dom'

import ModelEvaluation from '../components/common/ModelEvaluation.jsx'

const features = [
  [ScanLine, 'Single inspection', 'Classify one steel surface image and inspect its defect score.'],
  [Files, 'Batch inspection', 'Submit multiple images and review each result in upload order.'],
  [ScrollText, 'Traceable results', 'Keep the original image, model version, and human review with the inspection.'],
  [Activity, 'Operational visibility', 'Track inspection volume, defect-score distribution, and measured inference latency.'],
]

export default function Home() {
  return (
    <div className="public-page">
      <section className="public-hero" aria-labelledby="home-heading">
        <div className="public-hero__copy">
          <h1 id="home-heading">Steel surface inspection</h1>
          <p>Screen steel images for defects and keep predictions, original files, and human reviews together.</p>
          <div className="public-cta">
            <Link className="button button--accent" to="/inspection">
              Open workspace <ArrowRight size={17} aria-hidden="true" />
            </Link>
            <Link className="button" to="/how-it-works">How it works</Link>
          </div>
        </div>
        <figure className="public-hero__figure">
          <img src="/steel-mill.webp" alt="Illustration of a steel strip passing through mill rollers" width="1536" height="1024" />
          <figcaption>Illustrative image · AI-generated</figcaption>
        </figure>
      </section>

      <section className="public-section" aria-labelledby="workflow-heading">
        <div className="public-section__heading"><h2 id="workflow-heading">Inspection workflows</h2></div>
        <div className="feature-grid">
          {features.map(([Icon, title, description]) => (
            <article className="public-card" key={title}>
              <Icon size={21} aria-hidden="true" />
              <h3>{title}</h3>
              <p>{description}</p>
            </article>
          ))}
        </div>
      </section>
      <ModelEvaluation />
    </div>
  )
}
