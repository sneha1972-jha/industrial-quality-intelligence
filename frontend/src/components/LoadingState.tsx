export function LoadingState({ label }: { label: string }) {
  return (
    <p role="status" className="py-8 text-center text-sm text-slate-600">
      {label}
    </p>
  )
}
