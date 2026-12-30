/** An image that is still loading would be missing on paper. */
function finished(image: HTMLImageElement): Promise<void> {
  if (image.complete) return Promise.resolve()
  return new Promise((resolve) => {
    image.addEventListener('load', () => resolve(), { once: true })
    image.addEventListener('error', () => resolve(), { once: true })
  })
}

/** Open the print dialog of the browser. The title becomes the suggested name of the PDF file. */
export async function printReport(report: HTMLElement, reference: string): Promise<void> {
  await Promise.all([...report.querySelectorAll('img')].map(finished))
  // The user may have left the report in the meantime.
  if (!report.isConnected) return
  const title = document.title
  window.addEventListener('afterprint', () => (document.title = title), { once: true })
  document.title = reference
  window.print()
}
