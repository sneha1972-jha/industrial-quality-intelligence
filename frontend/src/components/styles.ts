/** Class names shared by buttons, links that look like buttons, and form controls. */
const focusRing =
  'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-700'

const button = `inline-flex min-h-10 items-center justify-center rounded px-4 py-2 text-sm font-medium aria-disabled:cursor-not-allowed aria-disabled:opacity-60 ${focusRing}`

export const primaryButton = `${button} bg-sky-800 text-white hover:bg-sky-900`
export const secondaryButton = `${button} border border-slate-400 bg-white hover:bg-slate-100`
export const textLink = `rounded font-medium text-sky-800 underline underline-offset-2 hover:text-sky-950 ${focusRing}`
export const textInput = `min-h-10 w-full rounded border border-slate-400 bg-white px-3 py-2 text-sm aria-invalid:border-red-700 disabled:bg-slate-100 ${focusRing}`
