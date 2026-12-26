import { AppShell } from './components/AppShell'
import { HealthStatus } from './features/health/HealthStatus'

export function App() {
  return (
    <AppShell>
      <h1 className="text-2xl font-semibold">System status</h1>
      <p className="mt-2 max-w-prose text-slate-600">
        The platform foundation is in place. Inspection features are not available yet.
      </p>
      <section
        aria-labelledby="backend-heading"
        className="mt-8 rounded border border-slate-300 bg-white p-6"
      >
        <h2 id="backend-heading" className="mb-4 text-lg font-semibold">
          Backend API
        </h2>
        <HealthStatus />
      </section>
    </AppShell>
  )
}
