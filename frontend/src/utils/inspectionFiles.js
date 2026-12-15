export const imageTypes = '.jpg,.jpeg,.png,image/jpeg,image/png'

const formatNumber = new Intl.NumberFormat('en', { maximumFractionDigits: 2 })

export function readableSize(bytes) {
  if (bytes >= 1024 ** 2) return `${formatNumber.format(bytes / 1024 ** 2)} MiB`
  if (bytes >= 1024) return `${formatNumber.format(bytes / 1024)} KiB`
  return `${bytes} bytes`
}

export function imageFileError(file) {
  if (!/\.(jpe?g|png)$/i.test(file.name)) return 'Choose a JPEG or PNG image.'
  if (file.size === 0) return 'The file is empty.'
  return ''
}
