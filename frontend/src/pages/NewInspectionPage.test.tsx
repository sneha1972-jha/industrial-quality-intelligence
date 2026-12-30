import { act, fireEvent, screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, it, vi } from 'vitest'

import { FakeUpload, makeInspection, startFakeBackend, startFakeUploads } from '../test/fakeBackend'
import { makeFile, startFakeImages } from '../test/fakeImages'
import { renderApp } from '../test/renderApp'

let images: ReturnType<typeof startFakeImages>
let backend: ReturnType<typeof startFakeBackend>

beforeEach(() => {
  vi.restoreAllMocks()
  images = startFakeImages({ width: 1200, height: 800 })
  backend = startFakeBackend([makeInspection(1)])
  startFakeUploads()
})

const imageInput = () => screen.getByLabelText(/^(Upload|Replace) image$/)
const choose = (file: File) => fireEvent.change(imageInput(), { target: { files: [file] } })
const submit = () => fireEvent.click(screen.getByRole('button', { name: /^Creat/ }))
const preview = () => screen.findByRole('img', { name: 'Preview of the selected file' })

async function fillForm(file = makeFile('png')) {
  fireEvent.click(screen.getByRole('radio', { name: 'Steel surface' }))
  fireEvent.click(screen.getByRole('radio', { name: 'Radiographic' }))
  fireEvent.click(screen.getByRole('radio', { name: 'In-process' }))
  fireEvent.change(screen.getByLabelText(/Batch reference/), { target: { value: ' LOT-7 ' } })
  choose(file)
  await preview()
}

async function startedUpload(): Promise<FakeUpload> {
  await waitFor(() => expect(FakeUpload.all).toHaveLength(1))
  return FakeUpload.all[0]!
}

it('names every missing field and moves to the first one', async () => {
  renderApp('/inspections/new')
  submit()

  expect(screen.getByRole('group', { name: 'Target' })).toHaveAccessibleDescription(
    'Select what is inspected.',
  )
  expect(screen.getByRole('group', { name: 'Imaging method' })).toHaveAccessibleDescription(
    'Select how the image was made.',
  )
  expect(screen.getByRole('group', { name: 'Inspection stage' })).toHaveAccessibleDescription(
    'Select the inspection stage.',
  )
  expect(imageInput()).toHaveAccessibleDescription(/Select an image\./)
  await waitFor(() => expect(screen.getByRole('radio', { name: 'Steel surface' })).toHaveFocus())
  expect(FakeUpload.all).toHaveLength(0)

  fireEvent.click(screen.getByRole('radio', { name: 'Weld' }))
  expect(screen.queryByText('Select what is inspected.')).not.toBeInTheDocument()
})

it('refuses a batch reference that is too long', async () => {
  renderApp('/inspections/new')
  await fillForm()
  const input = screen.getByLabelText(/Batch reference/)

  fireEvent.change(input, { target: { value: 'x'.repeat(101) } })
  expect(input).toHaveAccessibleDescription(/Use at most 100 characters\./)
  submit()
  expect(FakeUpload.all).toHaveLength(0)

  fireEvent.change(input, { target: { value: 'x'.repeat(100) } })
  submit()
  await startedUpload()
})

it('previews, replaces and removes an image, and frees its memory', async () => {
  renderApp('/inspections/new')
  choose(makeFile('png', 'first.png'))
  expect(await preview()).toHaveAttribute('src', expect.stringContaining('blob:'))
  expect(screen.getByText('first.png')).toBeInTheDocument()
  expect(screen.getByText('1,200 × 800 px (1 MP), 2 KB')).toBeInTheDocument()

  choose(makeFile('jpeg', 'second.jpg'))
  expect(await screen.findByText('second.jpg')).toBeInTheDocument()
  expect(screen.queryByText('first.png')).not.toBeInTheDocument()
  expect(images.openUrls.size).toBe(1)

  fireEvent.click(screen.getByRole('button', { name: 'Remove image' }))
  expect(screen.queryByRole('img')).not.toBeInTheDocument()
  expect(imageInput()).toHaveFocus()
  expect(images.openUrls.size).toBe(0)
})

it.each([
  ['a disguised file', makeFile('text', 'fake.png'), { width: 100, height: 100 }, /JPEG and PNG/],
  [
    'a large file',
    makeFile('png', 'a.png', 20 * 1024 * 1024 + 1),
    { width: 100, height: 100 },
    /larger than 20 MB/,
  ],
  ['a tiny image', makeFile('png'), { width: 31, height: 500 }, /at least 32 × 32/],
  ['too many pixels', makeFile('png'), { width: 5001, height: 5000 }, /25 megapixels/],
  ['a damaged image', makeFile('jpeg'), null, /cannot be opened/],
])('refuses %s with a reason', async (_case, file, size, reason) => {
  images.size = size
  renderApp('/inspections/new')
  choose(file)

  await waitFor(() => expect(imageInput()).toBeInvalid())
  expect(imageInput()).toHaveAccessibleDescription(reason)
  expect(screen.queryByRole('img')).not.toBeInTheDocument()
  expect(images.openUrls.size).toBe(0)

  // Submitting must not hide the precise reason.
  submit()
  expect(imageInput()).toHaveAccessibleDescription(reason)
})

it.each([
  ['the smallest size', { width: 32, height: 32 }, 100],
  ['the most pixels', { width: 5000, height: 5000 }, 100],
  ['the largest file', { width: 100, height: 100 }, 20 * 1024 * 1024],
])('accepts %s', async (_case, size, bytes) => {
  images.size = size
  renderApp('/inspections/new')
  choose(makeFile('png', 'limit.png', bytes))

  expect(await preview()).toBeInTheDocument()
})

it('uploads once, shows progress, then opens the new inspection', async () => {
  const router = renderApp('/inspections/new')
  const file = makeFile('png')
  await fillForm(file)
  submit()
  submit()

  const upload = await startedUpload()
  expect(upload.address).toBe('POST http://api.test/api/v1/inspections')
  expect([...upload.form.keys()]).toEqual([
    'target',
    'imaging_method',
    'stage',
    'batch_reference',
    'image',
  ])
  expect(upload.form.get('target')).toBe('steel_surface')
  expect(upload.form.get('imaging_method')).toBe('radiographic')
  expect(upload.form.get('stage')).toBe('in_process')
  expect(upload.form.get('batch_reference')).toBe('LOT-7')
  expect((upload.form.get('image') as File).name).toBe('plate.png')
  expect(await screen.findByRole('button', { name: 'Creating inspection…' })).toBeInTheDocument()
  expect(imageInput()).toBeDisabled()

  act(() => upload.progress(25, 100))
  expect(await screen.findByLabelText('Uploading image: 25%')).toHaveValue(25)
  act(() => upload.progress(100, 100))
  expect(await screen.findByText('Image received. Checking and saving…')).toBeInTheDocument()

  const created = makeInspection(2)
  backend.inspections.unshift(created)
  upload.answer(201, created)

  expect(await screen.findByRole('heading', { name: 'Inspection 0002aaaa' })).toBeInTheDocument()
  expect(router.state.location.pathname).toBe(`/inspections/${created.id}`)
  const notifications = screen.getByRole('region', { name: 'Notifications' })
  expect(notifications).toHaveTextContent('Inspection 0002aaaa was created.')
  fireEvent.click(within(notifications).getByRole('button', { name: 'Dismiss notification' }))
  expect(notifications).toBeEmptyDOMElement()
})

it('refreshes the dashboard and list after a creation', async () => {
  // Data that never becomes old is only loaded again if the creation asks for it.
  const router = renderApp('/', { staleTime: Infinity })
  const total = () => screen.getByRole('region', { name: 'Total inspections' })
  await waitFor(() => expect(total()).toHaveTextContent('1'))
  await act(() => router.navigate('/inspections'))
  await screen.findByText('1 inspection found')
  await act(() => router.navigate('/inspections/new'))
  await fillForm()
  submit()

  const created = makeInspection(2, { target: 'casting' })
  backend.inspections.unshift(created)
  ;(await startedUpload()).answer(201, created)
  await screen.findByRole('heading', { name: 'Inspection 0002aaaa' })

  await act(() => router.navigate('/inspections'))
  expect(await screen.findByText('2 inspections found')).toBeInTheDocument()
  await act(() => router.navigate('/'))
  await waitFor(() => expect(total()).toHaveTextContent('2'))
  await waitFor(() =>
    expect(screen.getByRole('link', { name: 'Casting' }).parentElement).toHaveTextContent(
      'Casting1',
    ),
  )
})

it.each([
  [415, 'unsupported_image_type', 'Only JPEG and PNG images are supported'],
  [422, 'animated_image', 'Animated images are not supported'],
  [422, 'invalid_image', 'The image is damaged or incomplete'],
  [413, 'upload_too_large', 'The image must not be larger than 20 MB'],
])('shows a refused image (%i %s) at the image field', async (status, code, detail) => {
  renderApp('/inspections/new')
  await fillForm()
  submit()
  ;(await startedUpload()).answer(status, { detail, code })

  const alert = await screen.findByRole('alert')
  expect(alert).toHaveTextContent(detail)
  expect(alert).toHaveTextContent('The inspection was not created')
  expect(alert).not.toHaveTextContent('check the inspection list')
  expect(imageInput()).toHaveAccessibleDescription(new RegExp(detail))
  await waitFor(() => expect(imageInput()).toHaveFocus())
  expect(screen.getByRole('region', { name: 'Notifications' })).toHaveTextContent(detail)
})

it('shows validation errors of the backend at their fields and can submit again', async () => {
  renderApp('/inspections/new')
  await fillForm()
  submit()
  ;(await startedUpload()).answer(422, {
    detail: 'Some values are missing or invalid',
    code: 'validation_error',
    errors: [{ field: 'batch_reference', message: 'must not contain control characters' }],
  })

  await waitFor(() =>
    expect(screen.getByLabelText(/Batch reference/)).toHaveAccessibleDescription(
      /must not contain control characters/,
    ),
  )
  // Nothing the user entered is lost.
  expect(screen.getByRole('radio', { name: 'Steel surface' })).toBeChecked()
  expect(await preview()).toBeInTheDocument()

  submit()
  await waitFor(() => expect(FakeUpload.all).toHaveLength(2))
})

it.each([
  ['the connection breaks', (upload: FakeUpload) => upload.breakConnection()],
  [
    'the database fails',
    (upload: FakeUpload) =>
      upload.answer(503, { detail: 'Not available', code: 'database_unavailable' }),
  ],
  ['the answer is not understood', (upload: FakeUpload) => upload.answer(201, 'nonsense')],
])('warns about a possible duplicate when %s', async (_case, fail) => {
  renderApp('/inspections/new')
  await fillForm()
  submit()
  fail(await startedUpload())

  expect(await screen.findByRole('alert')).toHaveTextContent(
    'check the inspection list, because this inspection may already have been saved',
  )
})
