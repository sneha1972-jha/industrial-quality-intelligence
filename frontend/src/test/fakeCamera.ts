import { vi } from 'vitest'

import { makeFile } from './fakeImages'

class FakeTrack extends EventTarget {
  readyState: 'live' | 'ended' = 'live'
  constructor(private readonly deviceId: string) {
    super()
  }
  getSettings() {
    return { deviceId: this.deviceId }
  }
  stop() {
    this.readyState = 'ended'
  }
}

const cameraError = (name: string) => new DOMException('refused', name)

/** jsdom has no camera, so this stands in for MediaDevices, the video and the canvas. */
export function startFakeCamera(names = ['Rear camera']) {
  const tracks: FakeTrack[] = []
  const state = {
    tracks,
    /** The name of the error with which the next requests fail */
    failure: null as string | null,
    /** Lets a test hold back the answer, as if the user were still thinking about it. */
    permission: Promise.resolve(),
    photo: makeFile('jpeg', 'canvas', 4096) as Blob | null,
    running: () => tracks.filter((track) => track.readyState === 'live'),
  }
  const getUserMedia = vi.fn<(wanted: { video: MediaTrackConstraints }) => Promise<unknown>>(
    async ({ video }) => {
      await state.permission
      if (state.failure) throw cameraError(state.failure)
      const wanted = (video.deviceId as { exact: string } | undefined)?.exact
      const track = new FakeTrack(wanted ?? 'camera-0')
      tracks.push(track)
      return { getTracks: () => [track], getVideoTracks: () => [track] }
    },
  )
  const enumerateDevices = async () => [
    { kind: 'audioinput', deviceId: 'microphone', label: 'Microphone' },
    ...names.map((label, index) => ({ kind: 'videoinput', deviceId: `camera-${index}`, label })),
  ]
  vi.stubGlobal('navigator', { ...navigator, mediaDevices: { getUserMedia, enumerateDevices } })

  const drawImage = vi.fn<() => void>()
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue({
    drawImage,
  } as unknown as GPUCanvasContext)
  const toBlob = vi
    .spyOn(HTMLCanvasElement.prototype, 'toBlob')
    .mockImplementation((callback) => callback(state.photo))
  return Object.assign(state, { getUserMedia, drawImage, toBlob })
}
