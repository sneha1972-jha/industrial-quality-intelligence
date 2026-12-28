import { useState } from 'react'

import { imageContentUrl } from '../../api/inspections'
import type { InspectionImage } from '../../api/inspectionTypes'
import { secondaryButton, textLink } from '../../components/styles'
import { formatBytes, formatDateTime, formatDimensions } from '../../format'
import { Fact, FactList } from './FactList'

const MEDIA_TYPE_LABELS: Record<string, string> = { 'image/jpeg': 'JPEG', 'image/png': 'PNG' }

/** The original image and the facts that the backend measured from it. */
export function InspectionImageView({ image }: { image: InspectionImage }) {
  const [state, setState] = useState<'loading' | 'loaded' | 'failed'>('loading')
  const [attempt, setAttempt] = useState(0)
  const url = imageContentUrl(image.id)

  return (
    <div className="space-y-6">
      <div className="relative flex min-h-72 items-center justify-center overflow-hidden rounded border border-slate-300 bg-slate-200">
        {state === 'failed' ? (
          <div className="p-6 text-center">
            <div role="alert">
              <p className="font-medium text-red-800">Image unavailable</p>
              <p className="mt-1 mb-4 text-sm text-slate-700">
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
              <p role="status" className="absolute text-sm text-slate-600">
                Loading image…
              </p>
            )}
            <img
              // The backend ignores the number. It makes the browser ask again after a failure.
              src={attempt === 0 ? url : `${url}?attempt=${attempt}`}
              alt={`Original file ${image.original_filename}`}
              onLoad={() => setState('loaded')}
              onError={() => setState('failed')}
              className="max-h-[70vh] max-w-full"
            />
          </>
        )}
      </div>
      {state === 'loaded' && (
        <a href={url} target="_blank" rel="noreferrer" className={`text-sm ${textLink}`}>
          Open original in a new tab
        </a>
      )}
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
    </div>
  )
}
