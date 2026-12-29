import { useId } from 'react'

interface ChoiceProps<T extends string> {
  legend: string
  /** The complete name for screen readers. */
  label: string
  options: readonly T[]
  labels: Record<T, string>
  value: T | null
  onChange: (value: T) => void
  onFocus?: () => void
}

/** One question with a few visible answers. */
export function Choice<T extends string>({
  legend,
  label,
  options,
  labels,
  value,
  onChange,
  onFocus,
}: ChoiceProps<T>) {
  const name = useId()
  return (
    <fieldset aria-label={label}>
      <legend className="mb-2 text-sm font-medium">{legend}</legend>
      <div className="flex flex-wrap gap-2">
        {options.map((option) => (
          <label
            key={option}
            className="flex min-h-10 flex-1 cursor-pointer items-center gap-2 rounded border border-line-strong px-3 py-2 text-sm whitespace-nowrap hover:bg-raised has-checked:border-accent has-checked:bg-accent/10 has-checked:font-medium has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-accent"
          >
            <input
              type="radio"
              name={name}
              value={option}
              checked={value === option}
              onChange={() => onChange(option)}
              onFocus={onFocus}
              className="size-4 accent-accent outline-none"
            />
            {labels[option]}
          </label>
        ))}
      </div>
    </fieldset>
  )
}
