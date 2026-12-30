import { type ReactNode, useState } from 'react'

import { imageContentUrl } from '../../api/inspections'
import type { InspectionImage } from '../../api/inspectionTypes'
import { secondaryButton, textLink } from '../../components/styles'
import { formatBytes, formatDateTime, formatDimensions } from '../../format'
import { fitImage, type Size } from '../analysis/geometry'
import { Fact, FactList } from './FactList'

const MEDIA_TYPE_LABELS: Record<string, string> = { 'image/jpeg': 'JPEG', 'image/png': 'PNG' }

interface InspectionImageViewProps {
  image: InspectionImage
  /** Drawn exactly over the displayed image. Receives its upright size in pixels. */
  overlay?: (size: Size) => ReactNode
}

/** The original image. If it cannot be loaded, the rest of the page keeps working. */
export function InspectionImageView({ image, overlay }: InspectionImageViewProps) {
  // Browsers apply the rotation of phone photos, so this is the size of the upright image.
  const [size, setSize] = useState<Size | null>(null)
  const [state, setState] = useState<'loading' | 'loaded' | 'failed'>('loading')
  const [attempt, setAttempt] = useState(0)
  const url = imageContentUrl(image.id)

  return (
    <div className="space-y-4">
      <div className="relative flex min-h-72 items-center print:min-h-0 justify-center overflow-hidden rounded border border-line bg-raised">
        {state === 'failed' ? (
          <div className="p-6 text-center">
            <div role="alert">
              <p className="font-medium text-critical">Image unavailable</p>
              <p className="mt-1 mb-4 text-sm text-muted">
                The inspection record is intact, but its image could not be loaded.
              </p>
            </div>
            <button
              type="button"
              onClick={() => {
                setAttempt(attempt + 1)
                setState('loading')
              }}
              className={secondaryButton}
            >
              Try again
            </button>
          </div>
        ) : (
          <>
            {state === 'loading' && (
              <p role="status" className="absolute text-sm text-muted">
                Loading image…
              </p>
            )}
            <div className="relative" style={size ? fitImage(size) : undefined}>
              <img
                // The backend ignores the number. It makes the browser ask again after a failure.
                src={attempt === 0 ? url : `${url}?attempt=${attempt}`}
                alt={`Original file ${image.original_filename}`}
                onLoad={({ currentTarget: { naturalWidth, naturalHeight } }) => {
                  setSize({ width: naturalWidth, height: naturalHeight })
                  setState('loaded')
                }}
                onError={() => setState('failed')}
                className={size ? 'block size-full' : 'max-h-[70vh] max-w-full'}
              />
              {state === 'loaded' && size && overlay?.(size)}
            </div>
          </>
        )}
      </div>
      {state === 'loaded' && (
        <a
          href={url}
          target="_blank"
          rel="noreferrer"
          className={`text-sm print:hidden ${textLink}`}
        >
          Open original in a new tab
        </a>
      )}
    </div>
  )
}

/** The facts that the backend measured from the uploaded file. */
export function ImageFacts({ image }: { image: InspectionImage }) {
  return (
    <FactList>
      <Fact name="File name">{image.original_filename}</Fact>
      <Fact name="Format">{MEDIA_TYPE_LABELS[image.media_type] ?? image.media_type}</Fact>
      <Fact name="Dimensions">{formatDimensions(image.width, image.height)}</Fact>
      <Fact name="File size">{formatBytes(image.byte_size)}</Fact>
      <Fact name="Uploaded">
        <time dateTime={image.created_at}>{formatDateTime(image.created_at)}</time>
      </Fact>
      <Fact name="SHA-256">
        <span className="font-mono text-xs">{image.sha256}</span>
      </Fact>
    </FactList>
  )
}
