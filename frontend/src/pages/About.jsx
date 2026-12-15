import { Link } from 'react-router-dom'

import ModelEvaluation from '../components/common/ModelEvaluation.jsx'
import { model } from '../data/modelEvaluation.js'

export default function About() {
  return (
    <div className="public-page">
      <header className="public-page__lead">
        <h1>About Hallmark</h1>
        <p>Hallmark helps quality teams screen steel surface images and maintain a record of each inspection.</p>
      </header>

      <div className="public-detail-grid">
        <section className="public-card">
          <h2>The inspection problem</h2>
          <p>Scratches and other surface irregularities can be subtle. Hallmark flags images for review and saves the source image next to the model result so an operator can examine the evidence.</p>
        </section>
        <section className="public-card">
          <h2>Dataset and model</h2>
          <p>The project uses the <a href="https://www.kaggle.com/competitions/severstal-steel-defect-detection/data">Severstal Steel Defect Detection dataset</a>. Hallmark reduces its defect annotations to image-level labels and fine-tunes a pretrained {model.name} to predict <strong>Defective</strong> or <strong>Non-defective</strong>.</p>
        </section>
        <section className="public-card">
          <h2>Scope and limitations</h2>
          <p>The classifier works on still images and returns one label per image. Small defects can be missed, and the score requires human interpretation. Results from the held-out dataset do not establish performance on a particular production line.</p>
        </section>
        <section className="public-card">
          <h2>Technology</h2>
          <p>The React and Vite frontend uses a FastAPI backend. PyTorch runs inference on CPU, PostgreSQL stores inspection metadata, and local storage retains images and generated reports.</p>
        </section>
      </div>

      <ModelEvaluation />
      <Link className="button" to="/how-it-works">See the inspection pipeline</Link>
    </div>
  )
}
