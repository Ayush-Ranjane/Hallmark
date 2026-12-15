export function utcDateBounds(start, end) {
  const bounds = {}
  if (start) bounds.start = new Date(`${start}T00:00:00Z`).toISOString()
  if (end) {
    const nextDay = new Date(`${end}T00:00:00Z`)
    nextDay.setUTCDate(nextDay.getUTCDate() + 1)
    bounds.end = nextDay.toISOString()
  }
  return bounds
}
