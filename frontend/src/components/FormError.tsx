/** Says why a form was not saved. */
export function FormError({ title, message }: { title: string; message: string }) {
  return (
    <div role="alert" className="rounded border border-critical/50 bg-critical/10 p-4 text-sm">
      <p className="font-medium text-critical">{title}</p>
      <p className="mt-1">{message}</p>
    </div>
  )
}
