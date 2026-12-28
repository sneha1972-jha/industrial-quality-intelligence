import { useId } from 'react'

export function UploadProgress({ fraction }: { fraction: number }) {
  const id = useId()
  const percent = Math.round(fraction * 100)
  const isUploaded = fraction >= 1
  return (
    <div>
      <label htmlFor={id} className="mb-2 block text-sm font-medium">
        {isUploaded ? 'Image received. Checking and saving…' : `Uploading image: ${percent}%`}
      </label>
      <progress id={id} value={percent} max={100} className="h-2 w-full accent-sky-800" />
    </div>
  )
}
