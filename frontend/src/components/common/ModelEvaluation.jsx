import { evaluationMetrics, model } from '../../data/modelEvaluation.js'

export default function ModelEvaluation() {
  return (
    <section className="public-section" aria-labelledby="evaluation-heading">
      <div className="public-section__heading">
        <h2 id="evaluation-heading">Independent test results</h2>
        <p>{model.name} v{model.version} · {model.testSamples.toLocaleString('en')} held-out images</p>
      </div>
      <dl className="evaluation-grid">
        {evaluationMetrics.map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
    </section>
  )
}
