import { type Ref, useId } from 'react'

import { FieldError } from './FieldError'

interface ChoiceFieldProps<T extends string> {
  label: string
  options: readonly T[]
  labels: Record<T, string>
  value: T | null
  error: string | undefined
  firstOptionRef: Ref<HTMLInputElement>
  onChange: (value: T) => void
}

/** A required choice between a few options that are all visible. */
export function ChoiceField<T extends string>({
  label,
  options,
  labels,
  value,
  error,
  firstOptionRef,
  onChange,
}: ChoiceFieldProps<T>) {
  const id = useId()
  const errorId = `${id}-error`
  return (
    <fieldset aria-describedby={error ? errorId : undefined}>
      <legend className="mb-2 text-sm font-medium">{label}</legend>
      <div className="grid gap-2 sm:grid-cols-3">
        {options.map((option, index) => (
          <label
            key={option}
            className="flex min-h-11 cursor-pointer items-center gap-3 rounded border border-line-strong bg-surface px-3 py-2 text-sm hover:bg-raised has-checked:border-accent has-checked:bg-accent/10 has-checked:font-medium has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-accent has-disabled:cursor-not-allowed has-disabled:opacity-60"
          >
            <input
              type="radio"
              name={id}
              value={option}
              ref={index === 0 ? firstOptionRef : undefined}
              checked={value === option}
              onChange={() => onChange(option)}
              className="size-4 accent-accent outline-none"
            />
            {labels[option]}
          </label>
        ))}
      </div>
      <FieldError id={errorId} message={error} />
    </fieldset>
  )
}
