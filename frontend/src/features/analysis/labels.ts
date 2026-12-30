import type { Detection, ModelKind } from '../../api/analyses'

export const MODEL_KIND_LABELS: Record<ModelKind, string> = {
  model: 'Trained model (experimental)',
  smoke_test: 'Smoke test',
  mock: 'Mock',
}

/** Shown with every result, because no model is approved for production yet. */
export const RESULT_WARNINGS: Record<ModelKind, string> = {
  model:
    'Experimental model, not approved for production. It can miss defects and report false ones. A person must check the whole image.',
  mock: 'Mock result. These findings are invented to test the software and say nothing about this part.',
  smoke_test:
    'Smoke test result. This model was only created to test the software. Its findings mean nothing.',
}

const ERROR_MESSAGES: Record<string, string> = {
  inference_unreachable: 'The AI service cannot be reached. Start it, then try again.',
  inference_timeout: 'The AI service took too long. Try again when the computer is less busy.',
  inference_failed: 'The AI service could not analyse the image. Its log contains the reason.',
  model_unavailable: 'The AI service has no usable model. Check its settings, then try again.',
  image_refused: 'The AI service cannot read this image.',
  invalid_result:
    'The AI service sent a result that does not follow the agreed format. It was not saved.',
  image_file_missing: 'The stored image file is missing.',
  image_file_changed: 'The stored image file differs from the uploaded one. It was not analysed.',
  interrupted: 'The analysis was interrupted, for example by a restart.',
}

export const analysisErrorMessage = (code: string) =>
  ERROR_MESSAGES[code] ?? 'An unexpected problem occurred. The backend log contains the reason.'

const score = new Intl.NumberFormat(undefined, {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})

/** Never as a percentage, because the score is not a probability. */
export const formatScore = (value: number) => score.format(value)

export const findingName = (item: Detection) =>
  `Finding ${item.position}: ${item.class_label}, score ${formatScore(item.confidence)}`
