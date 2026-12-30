import { type SubmitEvent, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router'

import {
  IMAGING_METHODS,
  type ImagingMethod,
  type Stage,
  STAGES,
  type Target,
  TARGETS,
} from '../../api/inspectionTypes'
import { primaryButton, secondaryButton, textInput } from '../../components/styles'
import { checkBatchReference } from '../inspections/batchReference'
import { IMAGING_METHOD_LABELS, STAGE_LABELS, TARGET_LABELS } from '../inspections/labels'
import { ChoiceField } from './ChoiceField'
import { FieldError } from './FieldError'
import { describeFailure, type Field, type FieldErrors, FIELDS, toFieldErrors } from './formErrors'
import { ImageField } from './ImageField'
import { UploadProgress } from './UploadProgress'
import { useCreateInspection } from './useCreateInspection'
import { useSelectedImage } from './useSelectedImage'

export function CreateInspectionForm() {
  const navigate = useNavigate()
  const creation = useCreateInspection()

  const [target, setTarget] = useState<Target | null>(null)
  const [imagingMethod, setImagingMethod] = useState<ImagingMethod | null>(null)
  const [stage, setStage] = useState<Stage | null>(null)
  const [batchReference, setBatchReference] = useState('')
  const [errors, setErrors] = useState<FieldErrors>({})

  const setError = (field: Field, message: string | undefined) =>
    setErrors((current) => ({ ...current, [field]: message }))
  const [isCameraOpen, setIsCameraOpen] = useState(false)
  const image = useSelectedImage((message) => setError('image', message))

  const inputs = useRef<Partial<Record<Field, HTMLInputElement | null>>>({})
  const inputRef = (field: Field) => (element: HTMLInputElement | null) => {
    inputs.current[field] = element
  }
  // State updates arrive too late to stop a very fast second click, so remember it here.
  const isSubmitting = useRef(false)

  function showErrors(found: FieldErrors) {
    setErrors(found)
    const first = FIELDS.find((field) => found[field])
    // Wait until the fields are enabled again, because disabled fields cannot get focus.
    if (first) setTimeout(() => inputs.current[first]?.focus())
  }

  function submit(event: SubmitEvent) {
    event.preventDefault()
    if (isSubmitting.current || image.isChecking) return

    if (
      !target ||
      !imagingMethod ||
      !stage ||
      !image.selected ||
      checkBatchReference(batchReference)
    ) {
      showErrors({
        target: target ? undefined : 'Select what is inspected.',
        imaging_method: imagingMethod ? undefined : 'Select how the image was made.',
        stage: stage ? undefined : 'Select the inspection stage.',
        batch_reference: checkBatchReference(batchReference) ?? undefined,
        // Keep a more precise message, such as "larger than 20 MB".
        image: image.selected ? undefined : (errors.image ?? 'Select an image.'),
      })
      return
    }

    isSubmitting.current = true
    // The camera must not run during the upload.
    setIsCameraOpen(false)
    setErrors({})
    creation.mutate(
      {
        target,
        imaging_method: imagingMethod,
        stage,
        batch_reference: batchReference.trim(),
        image: image.selected.file,
      },
      {
        onSuccess: (created) => {
          void navigate(`/inspections/${created.id}`)
        },
        onError: (error) => {
          showErrors(toFieldErrors(error))
        },
        onSettled: () => {
          isSubmitting.current = false
        },
      },
    )
  }

  const failure = creation.isError ? describeFailure(creation.error) : null

  return (
    <form noValidate onSubmit={submit} aria-label="New inspection">
      <fieldset
        disabled={creation.isPending}
        className="grid gap-8 rounded border border-line bg-surface p-6 lg:grid-cols-2"
      >
        <div className="min-w-0 space-y-6">
          <ChoiceField
            label="Target"
            options={TARGETS}
            labels={TARGET_LABELS}
            value={target}
            error={errors.target}
            firstOptionRef={inputRef('target')}
            onChange={(value) => {
              setTarget(value)
              setError('target', undefined)
            }}
          />
          <ChoiceField
            label="Imaging method"
            options={IMAGING_METHODS}
            labels={IMAGING_METHOD_LABELS}
            value={imagingMethod}
            error={errors.imaging_method}
            firstOptionRef={inputRef('imaging_method')}
            onChange={(value) => {
              setImagingMethod(value)
              setError('imaging_method', undefined)
            }}
          />
          <ChoiceField
            label="Inspection stage"
            options={STAGES}
            labels={STAGE_LABELS}
            value={stage}
            error={errors.stage}
            firstOptionRef={inputRef('stage')}
            onChange={(value) => {
              setStage(value)
              setError('stage', undefined)
            }}
          />
          <div>
            <label htmlFor="batch-reference" className="mb-2 block text-sm font-medium">
              Batch reference <span className="font-normal text-muted">(optional)</span>
            </label>
            <input
              id="batch-reference"
              ref={inputRef('batch_reference')}
              type="text"
              autoComplete="off"
              value={batchReference}
              onChange={({ target: input }) => {
                setBatchReference(input.value)
                setError('batch_reference', checkBatchReference(input.value) ?? undefined)
              }}
              aria-invalid={errors.batch_reference !== undefined}
              aria-describedby="batch-reference-hint batch-reference-error"
              className={textInput}
            />
            <p id="batch-reference-hint" className="mt-2 text-sm text-muted">
              Heat, lot or order number, up to 100 characters
            </p>
            <FieldError id="batch-reference-error" message={errors.batch_reference} />
          </div>
        </div>
        <div className="min-w-0">
          <ImageField
            selected={image.selected}
            isChecking={image.isChecking}
            error={errors.image}
            inputRef={inputRef('image')}
            isCameraOpen={isCameraOpen}
            onOpenCamera={() => setIsCameraOpen(true)}
            onCloseCamera={() => {
              setIsCameraOpen(false)
              // The button disappears, so move focus to the control that remains.
              inputs.current.image?.focus()
            }}
            onSelect={(file) => {
              setIsCameraOpen(false)
              void image.select(file)
              inputs.current.image?.focus()
            }}
            onRemove={() => {
              image.remove()
              inputs.current.image?.focus()
            }}
          />
        </div>
      </fieldset>

      <div className="mt-6 space-y-4">
        {failure && (
          <div role="alert" className="rounded border border-critical/50 bg-critical/10 p-4">
            <p className="font-medium text-critical">{failure.title}</p>
            <p className="mt-1 text-sm text-muted">{failure.advice}</p>
          </div>
        )}
        {creation.isPending && <UploadProgress fraction={creation.progress} />}
        <div className="flex flex-wrap gap-3">
          <button
            type="submit"
            aria-disabled={creation.isPending || image.isChecking}
            className={primaryButton}
          >
            {creation.isPending ? 'Creating inspection…' : 'Create inspection'}
          </button>
          {!creation.isPending && (
            <Link to="/inspections" className={secondaryButton}>
              Cancel
            </Link>
          )}
        </div>
      </div>
    </form>
  )
}
