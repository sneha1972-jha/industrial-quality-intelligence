export const MAX_BATCH_REFERENCE_LENGTH = 100

/** Return a message if the backend would refuse this batch reference, or null. */
export function checkBatchReference(value: string): string | null {
  const trimmed = value.trim()
  // Spreading counts whole characters, as the backend does.
  if ([...trimmed].length > MAX_BATCH_REFERENCE_LENGTH) {
    return `Use at most ${MAX_BATCH_REFERENCE_LENGTH} characters.`
  }
  if (/\p{Cc}/u.test(trimmed)) {
    return 'Remove tabs, line breaks and other control characters.'
  }
  return null
}
