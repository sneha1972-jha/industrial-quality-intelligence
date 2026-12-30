import { type ComponentProps, useId } from 'react'

import { textInput } from './styles'

interface TextFieldProps extends Omit<ComponentProps<'input'>, 'onChange' | 'value'> {
  label: string
  value: string
  hint?: string
  onChange: (value: string) => void
}

/** A labelled input for one line of text. */
export function TextField({ label, hint, onChange, ...input }: TextFieldProps) {
  const id = useId()
  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-sm font-medium">
        {label}
      </label>
      <input
        {...input}
        id={id}
        onChange={({ target }) => onChange(target.value)}
        aria-describedby={hint ? `${id}-hint` : undefined}
        className={textInput}
      />
      {hint && (
        <p id={`${id}-hint`} className="mt-1 text-sm text-muted">
          {hint}
        </p>
      )}
    </div>
  )
}
