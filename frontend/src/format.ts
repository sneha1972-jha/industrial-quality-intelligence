const dateTime = new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' })
const dateTimeWithZone = new Intl.DateTimeFormat(undefined, {
  dateStyle: 'medium',
  timeStyle: 'long',
})
const integer = new Intl.NumberFormat()
const oneDecimal = new Intl.NumberFormat(undefined, { maximumFractionDigits: 1 })

/** Show a time in the user's own time zone. */
export const formatDateTime = (iso: string) => dateTime.format(new Date(iso))
export const formatDateTimeWithZone = (iso: string) => dateTimeWithZone.format(new Date(iso))
export const formatCount = (value: number) => integer.format(value)

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${integer.format(bytes)} bytes`
  if (bytes < 1024 * 1024) return `${oneDecimal.format(bytes / 1024)} KB`
  return `${oneDecimal.format(bytes / (1024 * 1024))} MB`
}

export function formatDimensions(width: number, height: number): string {
  const megapixels = oneDecimal.format((width * height) / 1_000_000)
  return `${integer.format(width)} × ${integer.format(height)} px (${megapixels} MP)`
}
