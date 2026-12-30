import { type ReactNode, useCallback, useEffect, useId, useRef, useState } from 'react'

import { primaryButton, secondaryButton, textInput } from '../../components/styles'
import { useLocalImage } from '../../hooks/useLocalImage'
import { captureFrame } from './captureFrame'
import { type CameraProblem, useCamera } from './useCamera'

const PROBLEM_MESSAGES: Record<CameraProblem, string> = {
  insecure:
    'This browser does not offer a camera here. Cameras only work on https addresses and on localhost.',
  denied:
    'The camera was not allowed. Allow it in the settings of the browser for this page, then try again.',
  not_found: 'No suitable camera was found. Connect one, then try again.',
  busy: 'The camera cannot be used. Another program may be using it.',
  interrupted: 'The camera was disconnected or its permission was taken back.',
  paused: 'The camera was switched off, because this page was in the background.',
  unknown: 'The camera could not be started.',
}

interface CameraCaptureProps {
  /** Receives the photo only after the user has confirmed it. */
  onConfirm: (photo: File) => void
  onCancel: () => void
}

/** Take one photo: live picture, then a check of the photo. Nothing is uploaded here. */
export function CameraCapture({ onConfirm, onCancel }: CameraCaptureProps) {
  const [photo, setPhoto] = useState<File | null>(null)
  const [cameraId, setCameraId] = useState<string | null>(null)
  const region = useRef<HTMLElement>(null)

  // The controls change with every step, so the keyboard position must follow.
  useEffect(() => region.current?.focus(), [photo])

  return (
    <section
      ref={region}
      tabIndex={-1}
      aria-label="Camera"
      className="mt-4 overflow-hidden rounded border border-line outline-none focus-visible:outline-2 focus-visible:outline-accent"
    >
      {photo ? (
        <PhotoCheck photo={photo}>
          <button type="button" onClick={() => onConfirm(photo)} className={primaryButton}>
            Use photo
          </button>
          <button type="button" onClick={() => setPhoto(null)} className={secondaryButton}>
            Retake
          </button>
          <button type="button" onClick={onCancel} className={secondaryButton}>
            Cancel
          </button>
        </PhotoCheck>
      ) : (
        // Removing this component switches the camera off.
        <LiveCamera
          cameraId={cameraId}
          onChooseCamera={setCameraId}
          onCapture={setPhoto}
          onCancel={onCancel}
        />
      )}
    </section>
  )
}

function PhotoCheck({ photo, children }: { photo: File; children: ReactNode }) {
  const showFile = useLocalImage(photo)
  return (
    <>
      <div className="flex h-72 items-center justify-center bg-raised">
        <img ref={showFile} alt="Result of the capture" className="max-h-full max-w-full" />
      </div>
      <Controls>
        <p className="w-full text-sm">
          The camera is off. Check that the photo is sharp and evenly lit. The AI model was trained
          on line-scan images, so its quality on camera photos is not known.
        </p>
        {children}
      </Controls>
    </>
  )
}

interface LiveCameraProps {
  cameraId: string | null
  onChooseCamera: (id: string) => void
  onCapture: (photo: File) => void
  onCancel: () => void
}

function LiveCamera({ cameraId, onChooseCamera, onCapture, onCancel }: LiveCameraProps) {
  const selectId = useId()
  const { state, restart } = useCamera(cameraId)
  const video = useRef<HTMLVideoElement>(null)
  const [hasPicture, setHasPicture] = useState(false)
  const [captureFailed, setCaptureFailed] = useState(false)
  const isCapturing = useRef(false)
  const isMounted = useRef(true)
  useEffect(() => {
    isMounted.current = true
    return () => void (isMounted.current = false)
  }, [])

  const stream = state.status === 'live' ? state.stream : null
  const showStream = useCallback(
    (element: HTMLVideoElement) => {
      video.current = element
      element.srcObject = stream
      return () => {
        element.srcObject = null
        video.current = null
        setHasPicture(false)
      }
    },
    [stream],
  )

  async function capture() {
    if (!video.current || !hasPicture || isCapturing.current) return
    isCapturing.current = true
    setCaptureFailed(false)
    try {
      const photo = await captureFrame(video.current)
      if (isMounted.current) onCapture(photo)
    } catch {
      setCaptureFailed(true)
    } finally {
      isCapturing.current = false
    }
  }

  if (state.status === 'stopped') {
    return (
      <div className="space-y-4 p-4">
        <div role="alert" className="text-sm">
          <p className="font-medium text-critical">Camera not available</p>
          <p className="mt-1">{PROBLEM_MESSAGES[state.problem]}</p>
        </div>
        <div className="flex flex-wrap gap-3">
          {state.problem !== 'insecure' && (
            <button type="button" onClick={restart} className={primaryButton}>
              Start camera again
            </button>
          )}
          <button type="button" onClick={onCancel} className={secondaryButton}>
            Upload an image instead
          </button>
        </div>
      </div>
    )
  }

  return (
    <>
      <div className="relative flex h-72 items-center justify-center bg-raised">
        {stream && (
          <video
            ref={showStream}
            aria-label="Live camera picture"
            autoPlay
            muted
            playsInline
            onLoadedMetadata={() => setHasPicture(true)}
            className="max-h-full max-w-full"
          />
        )}
        {!hasPicture && (
          <p role="status" className="absolute p-4 text-center text-sm text-muted">
            Starting camera… Your browser may ask for permission.
          </p>
        )}
      </div>
      <Controls>
        {state.status === 'live' && state.cameras.length > 1 && (
          <div className="w-full">
            <label htmlFor={selectId} className="mb-1 block text-sm font-medium">
              Camera
            </label>
            <select
              id={selectId}
              value={state.activeId}
              onChange={({ target }) => onChooseCamera(target.value)}
              className={textInput}
            >
              {state.cameras.map((camera, index) => (
                <option key={camera.deviceId} value={camera.deviceId}>
                  {camera.label || `Camera ${index + 1}`}
                </option>
              ))}
            </select>
          </div>
        )}
        {captureFailed && (
          <p role="alert" className="w-full text-sm text-critical">
            The photo could not be taken. Try again.
          </p>
        )}
        <button
          type="button"
          aria-disabled={!hasPicture}
          onClick={() => void capture()}
          className={primaryButton}
        >
          Capture
        </button>
        <button type="button" onClick={onCancel} className={secondaryButton}>
          Cancel
        </button>
      </Controls>
    </>
  )
}

function Controls({ children }: { children: ReactNode }) {
  return <div className="flex flex-wrap gap-3 border-t border-line bg-surface p-4">{children}</div>
}
