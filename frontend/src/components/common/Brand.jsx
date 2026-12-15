import { Layers3 } from 'lucide-react'
import { Link } from 'react-router-dom'

export default function Brand() {
  return (
    <Link className="brand" to="/" aria-label="Hallmark home">
      <span className="brand__mark"><Layers3 size={19} aria-hidden="true" /></span>
      <span className="brand__name">Hallmark</span>
    </Link>
  )
}
