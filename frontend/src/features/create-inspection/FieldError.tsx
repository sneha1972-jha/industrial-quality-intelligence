export function FieldError({ id, message }: { id: string; message: string | undefined }) {
  if (!message) return null
  return (
    <p id={id} className="mt-2 text-sm font-medium text-critical">
      {message}
    </p>
  )
}
