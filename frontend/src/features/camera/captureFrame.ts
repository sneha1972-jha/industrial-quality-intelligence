/** High quality, because strong compression would hide fine surface details. */
const JPEG_QUALITY = 0.95

/** For example "camera-2026-12-30-14-05-09.jpg", in local time. */
function fileName(now: Date): string {
  const parts = [
    now.getFullYear(),
    now.getMonth() + 1,
    now.getDate(),
    now.getHours(),
    now.getMinutes(),
    now.getSeconds(),
  ]
  return `camera-${parts.map((part) => String(part).padStart(2, '0')).join('-')}.jpg`
}

/** Copy the current picture of a video into a JPEG file, in the full size of the camera. */
export async function captureFrame(video: HTMLVideoElement): Promise<File> {
  const canvas = document.createElement('canvas')
  canvas.width = video.videoWidth
  canvas.height = video.videoHeight
  const context = canvas.getContext('2d')
  if (!context || canvas.width === 0 || canvas.height === 0) {
    throw new Error('The camera has no picture')
  }
  context.drawImage(video, 0, 0)

  const blob = await new Promise<Blob | null>((resolve) => {
    canvas.toBlob(resolve, 'image/jpeg', JPEG_QUALITY)
  })
  if (!blob) throw new Error('The browser could not create the photo')
  const now = new Date()
  return new File([blob], fileName(now), { type: 'image/jpeg', lastModified: now.getTime() })
}
