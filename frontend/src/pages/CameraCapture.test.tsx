import { act, fireEvent, screen, waitFor } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'

import { FakeUpload, makeInspection, startFakeBackend, startFakeUploads } from '../test/fakeBackend'
import { startFakeCamera } from '../test/fakeCamera'
import { makeFile, startFakeImages } from '../test/fakeImages'
import { renderApp } from '../test/renderApp'

let images: ReturnType<typeof startFakeImages>
let camera: ReturnType<typeof startFakeCamera>

beforeEach(() => {
  vi.restoreAllMocks()
  images = startFakeImages({ width: 1920, height: 1080 })
  startFakeBackend([makeInspection(1)])
  startFakeUploads()
  camera = startFakeCamera()
})

const press = (name: string) => fireEvent.click(screen.getByRole('button', { name }))
const fileInput = () => screen.getByLabelText(/^(Upload|Replace) image$/)

function open() {
  const router = renderApp('/inspections/new')
  press('Take photo')
  return router
}

/** jsdom plays no video, so this reports the size that a camera would send. */
async function showPicture() {
  const video = await screen.findByLabelText('Live camera picture')
  Object.defineProperties(video, {
    videoWidth: { value: 1920, configurable: true },
    videoHeight: { value: 1080, configurable: true },
  })
  fireEvent.loadedMetadata(video)
  return video
}

async function capture() {
  await showPicture()
  press('Capture')
  await screen.findByRole('img', { name: 'Result of the capture' })
}

it('does not touch the camera before the user asks for it', () => {
  renderApp('/inspections/new')

  expect(fileInput()).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Take photo' })).toBeInTheDocument()
  expect(camera.getUserMedia).not.toHaveBeenCalled()
})

it('shows a live picture after the permission, without sound and with the rear camera', async () => {
  open()
  expect(screen.getByText(/Your browser may ask for permission/)).toBeInTheDocument()
  expect(screen.getByRole('region', { name: 'Camera' })).toHaveFocus()

  await showPicture()

  expect(screen.queryByText(/Your browser may ask for permission/)).not.toBeInTheDocument()
  expect(camera.getUserMedia).toHaveBeenCalledExactlyOnceWith({
    audio: false,
    video: expect.objectContaining({ facingMode: { ideal: 'environment' } }),
  })
  expect(camera.running()).toHaveLength(1)
  expect(FakeUpload.all).toHaveLength(0)
})

it('cannot capture before the camera has a picture', async () => {
  open()
  await screen.findByLabelText('Live camera picture')
  press('Capture')

  expect(screen.getByRole('button', { name: 'Capture' })).toHaveAttribute('aria-disabled', 'true')
  expect(camera.drawImage).not.toHaveBeenCalled()
})

it('switches the camera off after a capture and can take another photo', async () => {
  open()
  await capture()
  expect(camera.tracks).toHaveLength(1)
  expect(camera.running()).toHaveLength(0)
  expect(camera.toBlob).toHaveBeenCalledWith(expect.any(Function), 'image/jpeg', 0.95)

  press('Retake')
  await capture()
  expect(camera.tracks).toHaveLength(2)
  expect(camera.running()).toHaveLength(0)
  // Only the shown photo stays in memory.
  expect(images.openUrls.size).toBe(1)
  expect(FakeUpload.all).toHaveLength(0)
})

it('uploads a confirmed photo like any other file', async () => {
  open()
  fireEvent.click(screen.getByRole('radio', { name: 'Steel surface' }))
  fireEvent.click(screen.getByRole('radio', { name: 'Visual' }))
  fireEvent.click(screen.getByRole('radio', { name: 'Final' }))
  await capture()
  press('Use photo')

  expect(await screen.findByRole('img', { name: 'Preview of the selected file' })).toBeVisible()
  expect(screen.getByText(/^1,920 × 1,080 px/)).toBeInTheDocument()
  expect(screen.queryByRole('region', { name: 'Camera' })).not.toBeInTheDocument()
  press('Create inspection')

  await waitFor(() => expect(FakeUpload.all).toHaveLength(1))
  const [upload] = FakeUpload.all
  expect(upload?.address).toBe('POST http://api.test/api/v1/inspections')
  const photo = upload?.form.get('image') as File
  expect(photo.name).toMatch(/^camera-\d{4}(-\d{2}){5}\.jpg$/)
  expect(photo.type).toBe('image/jpeg')
  expect(photo.size).toBe(4096)
})

it.each([
  ['a small picture', { width: 31, height: 31 }, makeFile('jpeg'), /at least 32 × 32/],
  ['too many pixels', { width: 8000, height: 6000 }, makeFile('jpeg'), /25 megapixels/],
  [
    'a large file',
    { width: 100, height: 100 },
    makeFile('jpeg', 'a', 20 * 1024 * 1024 + 1),
    /larger than 20 MB/,
  ],
  ['another file type', { width: 100, height: 100 }, makeFile('text'), /Only JPEG and PNG/],
])('checks a photo like an uploaded file and refuses %s', async (_case, size, photo, reason) => {
  images.size = size
  camera.photo = photo
  open()
  await capture()
  press('Use photo')

  await waitFor(() => expect(fileInput()).toBeInvalid())
  expect(fileInput()).toHaveAccessibleDescription(reason)
})

it('explains a failed capture and keeps the camera ready', async () => {
  camera.photo = null
  open()
  await showPicture()
  press('Capture')

  expect(await screen.findByRole('alert')).toHaveTextContent('The photo could not be taken')
  expect(camera.running()).toHaveLength(1)
})

it.each([
  ['NotAllowedError', /was not allowed/],
  ['NotFoundError', /No suitable camera was found/],
  ['NotReadableError', /Another program may be using it/],
  ['SomethingNew', /could not be started/],
])('explains %s, can try again and offers the upload', async (failure, message) => {
  camera.failure = failure
  open()
  expect(await screen.findByRole('alert')).toHaveTextContent(message)

  camera.failure = null
  press('Start camera again')
  await showPicture()
  expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  expect(fileInput()).toBeEnabled()
})

it('explains a browser without a camera and leads back to the upload', async () => {
  vi.stubGlobal('navigator', { ...navigator, mediaDevices: undefined })
  open()

  expect(await screen.findByRole('alert')).toHaveTextContent(/only work on https/)
  press('Upload an image instead')
  expect(screen.queryByRole('region', { name: 'Camera' })).not.toBeInTheDocument()
  expect(fileInput()).toHaveFocus()
})

it('offers the choice between several cameras and stops the previous one', async () => {
  camera = startFakeCamera(['Rear camera', 'Front camera'])
  open()
  await showPicture()

  fireEvent.change(screen.getByRole('combobox', { name: 'Camera' }), {
    target: { value: 'camera-1' },
  })
  await waitFor(() => expect(camera.tracks).toHaveLength(2))
  await showPicture()

  expect(screen.getByRole('combobox', { name: 'Camera' })).toHaveDisplayValue('Front camera')
  expect(camera.running()).toEqual([camera.tracks[1]])
  // The choice also applies to the next photo.
  await capture()
  press('Retake')
  await waitFor(() => expect(camera.tracks).toHaveLength(3))
  expect(camera.tracks[2]?.getSettings().deviceId).toBe('camera-1')
})

it('shows no choice for a single camera', async () => {
  open()
  await showPicture()
  expect(screen.queryByRole('combobox')).not.toBeInTheDocument()
})

it.each([
  ['the user cancels', () => press('Cancel')],
  [
    'the user uploads a file instead',
    () => fireEvent.change(fileInput(), { target: { files: [makeFile('png')] } }),
  ],
])('stops every track when %s', async (_case, close) => {
  open()
  await showPicture()
  close()

  await waitFor(() => expect(camera.running()).toHaveLength(0))
  expect(screen.queryByRole('region', { name: 'Camera' })).not.toBeInTheDocument()
})

it('stops every track when the user leaves the page', async () => {
  const router = open()
  await showPicture()
  await act(() => router.navigate('/'))

  expect(camera.tracks).toHaveLength(1)
  expect(camera.running()).toHaveLength(0)
})

it('stops a camera that is allowed only after it was closed', async () => {
  let allow = () => {}
  camera.permission = new Promise((resolve) => (allow = resolve))
  open()
  press('Cancel')
  await act(async () => allow())

  await waitFor(() => expect(camera.tracks).toHaveLength(1))
  expect(camera.running()).toHaveLength(0)
})

it('stops in the background and starts again only when asked', async () => {
  open()
  await showPicture()
  const hidden = vi.spyOn(document, 'hidden', 'get').mockReturnValue(true)
  fireEvent(document, new Event('visibilitychange'))

  expect(screen.getByRole('alert')).toHaveTextContent('this page was in the background')
  expect(camera.running()).toHaveLength(0)
  hidden.mockReturnValue(false)
  fireEvent(document, new Event('visibilitychange'))
  expect(camera.tracks).toHaveLength(1)

  press('Start camera again')
  await showPicture()
  expect(camera.running()).toHaveLength(1)
})

it('notices a disconnected camera', async () => {
  open()
  await showPicture()
  act(() => void camera.tracks[0]?.dispatchEvent(new Event('ended')))

  expect(screen.getByRole('alert')).toHaveTextContent('disconnected')
})

it('does not run the camera during an upload', async () => {
  open()
  fireEvent.click(screen.getByRole('radio', { name: 'Steel surface' }))
  fireEvent.click(screen.getByRole('radio', { name: 'Visual' }))
  fireEvent.click(screen.getByRole('radio', { name: 'Final' }))
  fireEvent.change(fileInput(), { target: { files: [makeFile('png')] } })
  await screen.findByRole('img', { name: 'Preview of the selected file' })
  press('Take photo')
  await showPicture()
  press('Create inspection')

  await waitFor(() => expect(FakeUpload.all).toHaveLength(1))
  expect(camera.running()).toHaveLength(0)
})
