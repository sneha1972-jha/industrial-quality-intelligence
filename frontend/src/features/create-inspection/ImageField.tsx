import { type Ref, useId } from 'react'

import { secondaryButton } from '../../components/styles'
import { formatBytes, formatDimensions } from '../../format'
import { useLocalImage } from '../../hooks/useLocalImage'
import { CameraCapture } from '../camera/CameraCapture'
import type { ImageSize } from './checkImage'
import { FieldError } from './FieldError'

export interface SelectedImage {
  file: File
  size: ImageSize
}

interface ImageFieldProps {
  selected: SelectedImage | null
  isChecking: boolean
  error: string | undefined
  inputRef: Ref<HTMLInputElement>
  isCameraOpen: boolean
  onOpenCamera: () => void
  onCloseCamera: () => void
  /** Uploaded files and camera photos take the same way from here. */
  onSelect: (file: File) => void
  onRemove: () => void
}

export function ImageField({
  selected,
  isChecking,
  error,
  inputRef,
  isCameraOpen,
  onOpenCamera,
  onCloseCamera,
  onSelect,
  onRemove,
}: ImageFieldProps) {
  const id = useId()
  return (
    <div>
      <label htmlFor={id} className="mb-2 block text-sm font-medium">
        {selected ? 'Replace image' : 'Upload image'}
      </label>
      <input
        id={id}
        ref={inputRef}
        type="file"
        accept="image/jpeg,image/png"
        aria-invalid={error !== undefined}
        aria-describedby={`${id}-hint ${id}-error`}
        onChange={({ target }) => {
          const file = target.files?.[0]
          // Allow choosing the same file again after it was removed or corrected.
          target.value = ''
          if (file) onSelect(file)
        }}
        className="block w-full rounded border border-line-strong bg-surface text-sm text-transparent file:mr-4 file:min-h-10 file:cursor-pointer file:border-0 file:border-r file:border-line-strong file:bg-raised file:px-4 file:font-medium file:text-ink hover:file:bg-raised focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:opacity-60 aria-invalid:border-critical"
      />
      <p id={`${id}-hint`} className="mt-2 text-sm text-muted">
        JPEG or PNG, not animated, up to 20 MB, from 32 × 32 pixels to 25 megapixels
      </p>
      <FieldError id={`${id}-error`} message={error} />
      {!isCameraOpen && (
        <div className="mt-4">
          <p className="mb-2 text-sm font-medium">{selected ? 'Or take a new photo' : 'Or'}</p>
          <button type="button" onClick={onOpenCamera} className={secondaryButton}>
            Take photo
          </button>
        </div>
      )}
      <p role="status" className="text-sm text-muted">
        {isChecking && 'Checking image…'}
      </p>
      {isCameraOpen ? (
        <CameraCapture onConfirm={onSelect} onCancel={onCloseCamera} />
      ) : (
        selected && <Preview image={selected} onRemove={onRemove} />
      )}
    </div>
  )
}

function Preview({ image, onRemove }: { image: SelectedImage; onRemove: () => void }) {
  const showFile = useLocalImage(image.file)
  return (
    <figure className="mt-4 overflow-hidden rounded border border-line">
      <div className="flex h-72 items-center justify-center bg-raised">
        <img ref={showFile} alt="Preview of the selected file" className="max-h-full max-w-full" />
      </div>
      <figcaption className="flex flex-wrap items-center justify-between gap-4 border-t border-line bg-surface p-4 text-sm">
        <div className="min-w-0">
          <p className="font-medium break-all">{image.file.name}</p>
          <p className="mt-1 text-muted">
            {formatDimensions(image.size.width, image.size.height)}, {formatBytes(image.file.size)}
          </p>
        </div>
        <button type="button" onClick={onRemove} className={secondaryButton}>
          Remove image
        </button>
      </figcaption>
    </figure>
  )
}
