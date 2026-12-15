const headers = [
  'input_index', 'filename', 'status', 'inspection_id', 'label', 'defect_score',
  'threshold', 'model_version', 'error_code', 'error_message',
]

function csvCell(value) {
  let text = String(value ?? '')
  if (/^[=+@-]|^[\s\p{Cc}\p{Cf}]/u.test(text)) text = "'" + text
  return '"' + text.replaceAll('"', '""') + '"'
}

export function downloadBatchCsv(batch) {
  const rows = batch.results.map((item) => [
    item.input_index,
    item.filename,
    item.status,
    item.prediction?.inspection_id,
    item.prediction?.label,
    item.prediction?.defect_probability,
    item.prediction?.threshold,
    item.prediction?.model_version,
    item.error?.code,
    item.error?.message,
  ])
  const csv = [headers, ...rows].map((row) => row.map(csvCell).join(',')).join('\r\n')
  const url = URL.createObjectURL(new Blob(['\uFEFF', csv, '\r\n'], { type: 'text/csv;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = 'hallmark-batch-' + batch.batch_id + '.csv'
  document.body.append(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}
