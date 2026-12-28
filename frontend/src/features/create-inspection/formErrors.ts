import { ApiError } from '../../api/client'
import { errorMessage } from '../../api/errorMessage'

export const FIELDS = ['target', 'imaging_method', 'stage', 'batch_reference', 'image'] as const
export type Field = (typeof FIELDS)[number]
export type FieldErrors = Partial<Record<Field, string>>

const IMAGE_ERROR_CODES = [
  'upload_too_large',
  'unsupported_image_type',
  'invalid_image',
  'animated_image',
  'image_dimensions_not_allowed',
]

/** Show the backend's reasons at the fields they belong to. */
export function toFieldErrors(error: unknown): FieldErrors {
  if (!(error instanceof ApiError)) return {}
  if (IMAGE_ERROR_CODES.includes(error.code)) return { image: error.message }

  const errors: FieldErrors = {}
  for (const { field, message } of error.fieldErrors) {
    const known = FIELDS.find((name) => name === field)
    if (known) errors[known] = message
  }
  return errors
}

interface Failure {
  title: string
  advice: string
}

/** Explain a failed creation, including whether trying again is safe. */
export function describeFailure(error: unknown): Failure {
  // Without a documented refusal, the inspection may have been saved before the problem.
  const wasRefused = error instanceof ApiError && error.status < 500
  if (wasRefused) {
    return { title: 'The inspection was not created', advice: errorMessage(error) }
  }
  return {
    title: 'The inspection was not confirmed',
    advice: `${errorMessage(error)} Before you submit again, check the inspection list, because this inspection may already have been saved.`,
  }
}
