import { useEffect, useState } from 'react'

import { isRecord } from '../../api/client'

export type CameraProblem =
  'insecure' | 'denied' | 'not_found' | 'busy' | 'interrupted' | 'paused' | 'unknown'

export type CameraState =
  | { status: 'starting' }
  | { status: 'live'; stream: MediaStream; cameras: MediaDeviceInfo[]; activeId: string }
  | { status: 'stopped'; problem: CameraProblem }

const PROBLEMS: Record<string, CameraProblem> = {
  NotAllowedError: 'denied',
  SecurityError: 'denied',
  NotFoundError: 'not_found',
  OverconstrainedError: 'not_found',
  NotReadableError: 'busy',
  AbortError: 'busy',
}

/** Reads only the name, because not every camera error of a browser is an `Error`. */
function problemOf(error: unknown): CameraProblem {
  const name = isRecord(error) ? String(error.name) : ''
  return PROBLEMS[name] ?? 'unknown'
}

const stopStream = (stream: MediaStream) => {
  for (const track of stream.getTracks()) track.stop()
}

function openCamera(cameraId: string | null): Promise<MediaStream> {
  return navigator.mediaDevices.getUserMedia({
    audio: false,
    video: {
      // Without a choice, phones start with the rear camera. Other devices ignore this wish.
      ...(cameraId ? { deviceId: { exact: cameraId } } : { facingMode: { ideal: 'environment' } }),
      // The browser uses the closest size of the camera. It stays below the limit of 25 megapixels.
      width: { ideal: 3840 },
      height: { ideal: 2160 },
    },
  })
}

/** The list only adds a choice, so the camera also works without it. */
async function listCameras(): Promise<MediaDeviceInfo[]> {
  try {
    const devices = await navigator.mediaDevices.enumerateDevices()
    return devices.filter(({ kind, deviceId }) => kind === 'videoinput' && deviceId !== '')
  } catch {
    return []
  }
}

/**
 * Runs the camera exactly as long as the component exists and the page is visible.
 *
 * Every way out goes through the cleanup below, so the camera can never stay on by accident.
 */
export function useCamera(cameraId: string | null) {
  const [state, setState] = useState<CameraState>({ status: 'starting' })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let isCurrent = true
    let stream: MediaStream | null = null

    function stop(problem: CameraProblem) {
      if (!isCurrent) return
      isCurrent = false
      if (stream) stopStream(stream)
      setState({ status: 'stopped', problem })
    }

    async function start() {
      setState({ status: 'starting' })
      // Browsers only offer the camera on https addresses and on localhost.
      if (!navigator.mediaDevices?.getUserMedia) return stop('insecure')
      try {
        const opened = await openCamera(cameraId)
        // The user may have closed the camera while the browser asked for permission.
        if (!isCurrent) return stopStream(opened)
        stream = opened
        const [track] = opened.getVideoTracks()
        // For example when the cable is pulled or the permission is taken back.
        track?.addEventListener('ended', () => stop('interrupted'))

        // Browsers tell the names of the cameras only after the permission.
        const cameras = await listCameras()
        if (!isCurrent) return
        const activeId = track?.getSettings().deviceId ?? ''
        setState({ status: 'live', stream: opened, cameras, activeId })
      } catch (error) {
        stop(problemOf(error))
      }
    }

    const stopInBackground = () => {
      if (document.hidden) stop('paused')
    }
    document.addEventListener('visibilitychange', stopInBackground)
    void start()

    return () => {
      isCurrent = false
      document.removeEventListener('visibilitychange', stopInBackground)
      if (stream) stopStream(stream)
    }
  }, [cameraId, attempt])

  return { state, restart: () => setAttempt((current) => current + 1) }
}
