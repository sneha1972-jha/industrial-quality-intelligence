import { fireEvent, screen } from '@testing-library/react'
import { expect, it } from 'vitest'

import { makeInspection, startFakeBackend } from '../test/fakeBackend'
import { renderApp } from '../test/renderApp'

const inspection = makeInspection(1, { updated_at: '2026-12-28T12:30:00Z' })
const [image] = inspection.images
const imageUrl = `http://api.test/api/v1/images/${image?.id}/content`

const fact = (name: string) => screen.getByText(name, { selector: 'dt' }).nextElementSibling

it('shows all facts and the original image', async () => {
  startFakeBackend([inspection])
  renderApp(`/inspections/${inspection.id}`)

  expect(screen.getByRole('status')).toHaveTextContent('Loading inspection')
  expect(await screen.findByRole('heading', { name: 'Details' })).toBeInTheDocument()
  expect(fact('Inspection ID')).toHaveTextContent(inspection.id)
  expect(fact('Status')).toHaveTextContent('Pending')
  expect(fact('Target')).toHaveTextContent('Weld')
  expect(fact('Imaging method')).toHaveTextContent('Visual')
  expect(fact('Inspection stage')).toHaveTextContent('Final')
  expect(fact('Batch reference')).toHaveTextContent('HEAT-1')
  expect(fact('Created')?.querySelector('time')).toHaveAttribute('datetime', inspection.created_at)
  expect(fact('Updated')?.querySelector('time')).toHaveAttribute('datetime', inspection.updated_at)
  expect(fact('File name')).toHaveTextContent('plate-1.png')
  expect(fact('Format')).toHaveTextContent('PNG')
  expect(fact('Dimensions')).toHaveTextContent('1,200 × 800 px (1 MP)')
  expect(fact('File size')).toHaveTextContent('1.5 KB')

  const picture = screen.getByRole('img', { name: 'Original file plate-1.png' })
  expect(picture).toHaveAttribute('src', imageUrl)
  fireEvent.load(picture)
  expect(screen.getByRole('link', { name: 'Open original in a new tab' })).toHaveAttribute(
    'href',
    imageUrl,
  )
})

it('offers no way to edit or delete, and no analysis of a weld', async () => {
  startFakeBackend([inspection])
  renderApp(`/inspections/${inspection.id}`)
  await screen.findByRole('heading', { name: 'Details' })

  // The only possible action for the inspection is a human review.
  await screen.findByText(/The AI model only knows photographs of steel surfaces/)
  expect(screen.getAllByRole('button').map((button) => button.textContent)).toEqual([
    'Log out',
    'Save review',
  ])
})

it('keeps the facts visible when the image is unavailable, and can load it again', async () => {
  startFakeBackend([inspection])
  renderApp(`/inspections/${inspection.id}`)

  fireEvent.error(await screen.findByRole('img'))
  expect(screen.getByRole('alert')).toHaveTextContent('Image unavailable')
  expect(screen.queryByRole('img')).not.toBeInTheDocument()
  expect(fact('File name')).toHaveTextContent('plate-1.png')

  fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
  // A new address, so that the browser does not answer with the remembered failure.
  expect(screen.getByRole('img')).toHaveAttribute('src', `${imageUrl}?attempt=1`)
})

it('explains an unknown inspection without repeating the request', async () => {
  const backend = startFakeBackend([])
  renderApp(`/inspections/${inspection.id}`)

  expect(await screen.findByText('Inspection not found')).toBeInTheDocument()
  expect(backend.requests(`/api/v1/inspections/${inspection.id}`)).toHaveLength(1)
})

it('explains a failure and recovers when the user tries again', async () => {
  const backend = startFakeBackend([inspection])
  backend.overrides.set(`/api/v1/inspections/${inspection.id}`, () =>
    Promise.reject(new TypeError('Failed to fetch')),
  )
  renderApp(`/inspections/${inspection.id}`)

  expect(await screen.findByRole('alert')).toHaveTextContent('The backend cannot be reached')
  backend.overrides.clear()
  fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
  expect(await screen.findByRole('heading', { name: 'Details' })).toBeInTheDocument()
})
