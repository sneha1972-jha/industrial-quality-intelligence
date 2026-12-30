import type { CSSProperties } from 'react'

export interface Size {
  width: number
  height: number
}

export interface Box {
  x1: number
  y1: number
  x2: number
  y2: number
}

const percent = (part: number, whole: number) => `${(part / whole) * 100}%`

/**
 * Place a box over the displayed image.
 *
 * Percentages of the original size stay correct for every display size, without measuring.
 */
export function boxPosition(box: Box, image: Size): CSSProperties {
  return {
    left: percent(box.x1, image.width),
    top: percent(box.y1, image.height),
    width: percent(box.x2 - box.x1, image.width),
    height: percent(box.y2 - box.y1, image.height),
  }
}

/** Fit the image into the available space without distorting or enlarging it. */
export function fitImage({ width, height }: Size): CSSProperties {
  return {
    width: `min(100%, ${width}px, ${(70 * width) / height}vh)`,
    aspectRatio: `${width} / ${height}`,
  }
}

/** The part of the image around a box, with some surroundings and never outside the image. */
export function cropAround(box: Box, image: Size): Box {
  const margin = 0.25 * Math.max(box.x2 - box.x1, box.y2 - box.y1)
  return {
    x1: Math.max(0, box.x1 - margin),
    y1: Math.max(0, box.y1 - margin),
    x2: Math.min(image.width, box.x2 + margin),
    y2: Math.min(image.height, box.y2 + margin),
  }
}

/** Place the box itself inside its crop. */
export function boxInCrop(box: Box, crop: Box): CSSProperties {
  const moved = {
    x1: box.x1 - crop.x1,
    y1: box.y1 - crop.y1,
    x2: box.x2 - crop.x1,
    y2: box.y2 - crop.y1,
  }
  return boxPosition(moved, { width: crop.x2 - crop.x1, height: crop.y2 - crop.y1 })
}

/** Enlarge and move the image so that exactly the crop fills its frame. */
export function cropPosition(crop: Box, image: Size): CSSProperties {
  const width = crop.x2 - crop.x1
  const height = crop.y2 - crop.y1
  return {
    left: percent(-crop.x1, width),
    top: percent(-crop.y1, height),
    width: percent(image.width, width),
    height: percent(image.height, height),
  }
}

export const area = (box: Box) => (box.x2 - box.x1) * (box.y2 - box.y1)
