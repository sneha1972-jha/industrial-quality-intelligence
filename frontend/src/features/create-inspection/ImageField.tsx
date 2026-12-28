import { type Ref, useId } from 'react'

import { secondaryButton } from '../../components/styles'
import { formatBytes, formatDimensions } from '../../format'
import { useLocalImage } from '../../hooks/useLocalImage'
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
  onSelect: (file: File) => void
  onRemove: () => void
}

export function ImageField({
  selected,
  isChecking,
  error,
  inputRef,
  onSelect,
  onRemove,
}: ImageFieldProps) {
  const id = useId()
  return (
    <div>
      <label htmlFor={id} className="mb-2 block text-sm font-medium">
        {selected ? 'Replace image' : 'Image'}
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
        className="block w-full rounded border border-slate-400 bg-white text-sm text-transparent file:mr-4 file:min-h-10 file:cursor-pointer file:border-0 file:border-r file:border-slate-400 file:bg-slate-100 file:px-4 file:font-medium file:text-slate-900 hover:file:bg-slate-200 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-700 disabled:opacity-60 aria-invalid:border-red-700"
      />
      <p id={`${id}-hint`} className="mt-2 text-sm text-slate-600">
        JPEG or PNG, not animated, up to 20 MB, from 32 × 32 pixels to 25 megapixels
      </p>
      <FieldError id={`${id}-error`} message={error} />
      <p role="status" className="text-sm text-slate-600">
        {isChecking && 'Checking image…'}
      </p>
      {selected && <Preview image={selected} onRemove={onRemove} />}
    </div>
  )
}

function Preview({ image, onRemove }: { image: SelectedImage; onRemove: () => void }) {
  const showFile = useLocalImage(image.file)
  return (
    <figure className="mt-4 overflow-hidden rounded border border-slate-300">
      <div className="flex h-72 items-center justify-center bg-slate-200">
        <img ref={showFile} alt="Preview of the selected file" className="max-h-full max-w-full" />
      </div>
      <figcaption className="flex flex-wrap items-center justify-between gap-4 border-t border-slate-300 bg-white p-4 text-sm">
        <div className="min-w-0">
          <p className="font-medium break-all">{image.file.name}</p>
          <p className="mt-1 text-slate-600">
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
