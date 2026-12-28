import { useRef, useState } from 'react'

import { checkImage } from './checkImage'
import type { SelectedImage } from './ImageField'

/** Holds the chosen image after checking it. */
export function useSelectedImage(onError: (message: string | undefined) => void) {
  const [selected, setSelected] = useState<SelectedImage | null>(null)
  const [isChecking, setIsChecking] = useState(false)
  const latestCheck = useRef(0)

  async function select(file: File) {
    const thisCheck = ++latestCheck.current
    setSelected(null)
    setIsChecking(true)
    onError(undefined)

    const result = await checkImage(file)
    // Ignore the answer if the user has chosen or removed a file in the meantime.
    if (thisCheck !== latestCheck.current) return
    setIsChecking(false)
    if (result.ok) {
      setSelected({ file, size: result.size })
    } else {
      onError(result.message)
    }
  }

  function remove() {
    latestCheck.current++
    setSelected(null)
    setIsChecking(false)
    onError(undefined)
  }

  return { selected, isChecking, select, remove }
}
