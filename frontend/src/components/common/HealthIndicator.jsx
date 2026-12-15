import { useEffect, useState } from 'react'

import { getHealth } from '../../services/api.js'

const labels = {
  checking: 'Checking API',
  ready: 'API ready',
  not_ready: 'API unavailable',
  offline: 'API offline',
}

export default function HealthIndicator() {
  const [status, setStatus] = useState('checking')

  useEffect(() => {
    const controller = new AbortController()
    let timer

    async function checkHealth() {
      try {
        const health = await getHealth(controller.signal)
        if (!controller.signal.aborted) setStatus(health.status)
      } catch {
        if (!controller.signal.aborted) setStatus('offline')
      } finally {
        if (!controller.signal.aborted) timer = window.setTimeout(checkHealth, 30000)
      }
    }

    checkHealth()
    return () => {
      controller.abort()
      window.clearTimeout(timer)
    }
  }, [])

  return (
    <span className="health-indicator" role="status" data-status={status}>
      <span className="health-indicator__dot" aria-hidden="true" />
      {labels[status]}
    </span>
  )
}
