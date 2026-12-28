import { primaryButton } from '../components/styles'

/** Shown instead of a blank page if a programming error stops the interface. */
export function CrashPage() {
  return (
    <main role="alert" className="mx-auto max-w-xl px-6 py-16 text-slate-900">
      <h1 className="text-2xl font-semibold">Something went wrong</h1>
      <p className="mt-2 mb-6 text-slate-600">
        The page stopped because of an unexpected problem. Saved inspections are not affected.
      </p>
      <a href="/" className={primaryButton}>
        Reload the dashboard
      </a>
    </main>
  )
}
