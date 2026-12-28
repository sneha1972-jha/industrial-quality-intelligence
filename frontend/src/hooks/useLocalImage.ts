import { useCallback } from 'react'

/** Returns a `ref` that makes an <img> show a local file and frees its memory afterwards. */
export function useLocalImage(file: File) {
  return useCallback(
    (image: HTMLImageElement) => {
      const url = URL.createObjectURL(file)
      image.src = url
      return () => URL.revokeObjectURL(url)
    },
    [file],
  )
}
