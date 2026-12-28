/**
 * Quick checks that save the user a useless upload.
 *
 * The backend decides: it repeats these checks and also decodes the complete file.
 * Its limits are in backend/app/core/request_checks.py and services/image_validation.py.
 */
export const MAX_IMAGE_BYTES = 20 * 1024 * 1024
export const MIN_SIDE_PIXELS = 32
export const MAX_PIXELS = 25_000_000

const JPEG_SIGNATURE = [0xff, 0xd8, 0xff]
const PNG_SIGNATURE = [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]

export interface ImageSize {
  width: number
  height: number
}

export type ImageCheck = { ok: true; size: ImageSize } | { ok: false; message: string }

/** Let the browser open the image to learn its size. */
function readSize(file: File): Promise<ImageSize> {
  const url = URL.createObjectURL(file)
  return new Promise<ImageSize>((resolve, reject) => {
    const image = new Image()
    image.onload = () => resolve({ width: image.naturalWidth, height: image.naturalHeight })
    image.onerror = () => reject(new Error('The browser cannot open this image'))
    image.src = url
  }).finally(() => URL.revokeObjectURL(url))
}

const refuse = (message: string): ImageCheck => ({ ok: false, message })

export async function checkImage(file: File): Promise<ImageCheck> {
  if (file.size > MAX_IMAGE_BYTES) {
    return refuse('The image is larger than 20 MB. Choose a smaller file.')
  }

  try {
    // The first bytes show the real type. A file name can say anything.
    const start = new Uint8Array(await file.slice(0, PNG_SIGNATURE.length).arrayBuffer())
    const startsWith = (signature: number[]) =>
      signature.every((byte, index) => start[index] === byte)
    if (!startsWith(JPEG_SIGNATURE) && !startsWith(PNG_SIGNATURE)) {
      return refuse('Only JPEG and PNG images are supported.')
    }

    const size = await readSize(file)
    if (Math.min(size.width, size.height) < MIN_SIDE_PIXELS) {
      return refuse('The image must be at least 32 × 32 pixels.')
    }
    if (size.width * size.height > MAX_PIXELS) {
      return refuse('The image must not have more than 25 megapixels.')
    }
    return { ok: true, size }
  } catch {
    return refuse('The image cannot be opened. It may be damaged.')
  }
}
