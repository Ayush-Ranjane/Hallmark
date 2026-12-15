import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL?.trim() || 'http://127.0.0.1:8000',
  timeout: 10000,
})

export async function getDashboardSummary(filters, signal) {
  const { data } = await api.get('/dashboard/summary', { params: filters, signal })
  return data
}

export async function getInspectionAnalytics(filters, signal) {
  const [trends, distribution, latency] = await Promise.all([
    api.get('/analytics/trends', { params: filters, signal }),
    api.get('/analytics/distribution', { params: filters, signal }),
    api.get('/analytics/latency', { params: filters, signal }),
  ])
  return { trends: trends.data, distribution: distribution.data, latency: latency.data }
}

export async function listInspections(filters, signal) {
  const { data } = await api.get('/inspections', { params: filters, signal })
  return data
}

export async function listReports(page, signal) {
  const { data } = await api.get('/reports', { params: { page }, signal })
  return data
}

export async function generateReport(report, signal) {
  const { data } = await api.post('/reports/generate', report, { signal, timeout: 120000 })
  return data
}

export function reportDownloadUrl(id) {
  return api.getUri({ url: '/reports/' + encodeURIComponent(id) + '/download' })
}

export function inspectionImageUrl(id) {
  return api.getUri({ url: '/inspections/' + encodeURIComponent(id) + '/image' })
}

export async function getInspection(id, signal) {
  const { data } = await api.get('/inspections/' + encodeURIComponent(id), { signal })
  return data
}

export function inspectionHeatmapUrl(id) {
  return api.getUri({ url: '/inspections/' + encodeURIComponent(id) + '/gradcam' })
}

export async function explainInspection(id, signal) {
  const { data } = await api.post('/inspections/' + encodeURIComponent(id) + '/explain', null, {
    signal,
    timeout: 60000,
  })
  return data
}

export async function submitInspectionReview(id, review, signal) {
  const { data } = await api.post('/inspections/' + encodeURIComponent(id) + '/feedback', review, { signal })
  return data
}

export async function predictImage(file, signal) {
  const form = new FormData()
  form.append('file', file)
  const { data } = await api.post('/predict', form, { signal, timeout: 30000 })
  return data
}

export async function predictBatch(files, signal) {
  const form = new FormData()
  for (const file of files) form.append('files', file)
  const { data } = await api.post('/predict/batch', form, { signal, timeout: 60000 })
  return data
}

export async function getHealth(signal) {
  const { data } = await api.get('/health', {
    signal,
    validateStatus: (status) => status === 200 || status === 503,
  })
  if (data?.status !== 'ready' && data?.status !== 'not_ready') {
    throw new Error('Invalid health response')
  }
  return data
}
