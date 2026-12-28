import { vi } from 'vitest'

const PNG_START = [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]
const JPEG_START = [0xff, 0xd8, 0xff, 0xe0]

export function makeFile(kind: 'png' | 'jpeg' | 'text', name = 'plate.png', bytes = 2048): File {
  const start = { png: PNG_START, jpeg: JPEG_START, text: [0x68, 0x69] }[kind]
  const content = new Uint8Array(bytes)
  content.set(start)
  return new File([content], name)
}

/**
 * jsdom cannot decode images, so this decides what the browser finds in a file.
 * `null` means that the browser cannot open it.
 */
export function startFakeImages(size: { width: number; height: number } | null) {
  const openUrls = new Set<string>()
  let count = 0
  vi.spyOn(URL, 'createObjectURL').mockImplementation(() => {
    const url = `blob:test/${++count}`
    openUrls.add(url)
    return url
  })
  vi.spyOn(URL, 'revokeObjectURL').mockImplementation((url) => void openUrls.delete(url))

  const state = { size, openUrls }
  vi.stubGlobal(
    'Image',
    class {
      onload = () => {}
      onerror = () => {}
      naturalWidth = 0
      naturalHeight = 0
      set src(_url: string) {
        queueMicrotask(() => {
          if (!state.size) return this.onerror()
          this.naturalWidth = state.size.width
          this.naturalHeight = state.size.height
          this.onload()
        })
      }
    },
  )
  return state
}
