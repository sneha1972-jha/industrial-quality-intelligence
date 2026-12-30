import { expect, it } from 'vitest'

import { boxInCrop, boxPosition, cropAround, cropPosition, fitImage } from './geometry'

const image = { width: 2000, height: 1000 }

it('maps original pixels to shares of the displayed image', () => {
  expect(boxPosition({ x1: 500, y1: 100, x2: 1500, y2: 350 }, image)).toEqual({
    left: '25%',
    top: '10%',
    width: '50%',
    height: '25%',
  })
})

it('covers the whole image with a box of the same size', () => {
  expect(boxPosition({ x1: 0, y1: 0, x2: 2000, y2: 1000 }, image)).toEqual({
    left: '0%',
    top: '0%',
    width: '100%',
    height: '100%',
  })
})

it('keeps the proportions and never enlarges the image', () => {
  expect(fitImage(image)).toEqual({
    width: 'min(100%, 2000px, 140vh)',
    aspectRatio: '2000 / 1000',
  })
})

it('crops with surroundings, but not beyond the image', () => {
  expect(cropAround({ x1: 400, y1: 400, x2: 800, y2: 600 }, image)).toEqual({
    x1: 300,
    y1: 300,
    x2: 900,
    y2: 700,
  })
  expect(cropAround({ x1: 0, y1: 0, x2: 2000, y2: 1000 }, image)).toEqual({
    x1: 0,
    y1: 0,
    x2: 2000,
    y2: 1000,
  })
})

it('moves the enlarged image so that the crop fills the frame', () => {
  expect(cropPosition({ x1: 500, y1: 250, x2: 1000, y2: 500 }, image)).toEqual({
    left: '-100%',
    top: '-100%',
    width: '400%',
    height: '400%',
  })
})

it('places the box inside its crop', () => {
  const box = { x1: 120, y1: 80, x2: 360, y2: 480 }
  const crop = { x1: 20, y1: 0, x2: 420, y2: 500 }
  expect(boxInCrop(box, crop)).toEqual({ left: '25%', top: '16%', width: '60%', height: '80%' })
})
