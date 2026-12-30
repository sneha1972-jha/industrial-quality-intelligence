/** Class names shared by buttons, links that look like buttons, and form controls. */
const focusRing =
  'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent'

const button = `inline-flex min-h-10 items-center justify-center rounded px-4 py-2 text-sm font-medium aria-disabled:cursor-not-allowed aria-disabled:opacity-60 ${focusRing}`

export const primaryButton = `${button} bg-accent text-on-accent hover:bg-accent-strong`
export const secondaryButton = `${button} border border-line-strong bg-surface hover:bg-raised`
export const textLink = `rounded font-medium text-accent underline underline-offset-2 hover:text-accent-strong ${focusRing}`
export const textInput = `min-h-10 w-full rounded border border-line-strong bg-surface px-3 py-2 text-sm aria-invalid:border-critical disabled:bg-raised ${focusRing}`
