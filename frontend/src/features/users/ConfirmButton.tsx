import { useEffect, useRef, useState } from 'react'

import { primaryButton, secondaryButton } from '../../components/styles'

interface ConfirmButtonProps {
  label: string
  question: string
  isPending: boolean
  onConfirm: () => void
}

/** Asks once more before something that interrupts another person. */
export function ConfirmButton({ label, question, isPending, onConfirm }: ConfirmButtonProps) {
  const [isAsking, setIsAsking] = useState(false)
  const confirm = useRef<HTMLButtonElement>(null)

  // The first button disappears, so move focus to the one that replaces it.
  useEffect(() => {
    if (isAsking) confirm.current?.focus()
  }, [isAsking])

  if (!isAsking) {
    return (
      <button type="button" onClick={() => setIsAsking(true)} className={secondaryButton}>
        {isPending ? 'Please wait…' : label}
      </button>
    )
  }
  return (
    <div role="group" aria-label={label} className="rounded border border-line-strong p-4 text-sm">
      <p className="mb-3">{question}</p>
      <div className="flex flex-wrap gap-3">
        <button
          type="button"
          ref={confirm}
          onClick={() => {
            setIsAsking(false)
            if (!isPending) onConfirm()
          }}
          className={primaryButton}
        >
          {label}
        </button>
        <button type="button" onClick={() => setIsAsking(false)} className={secondaryButton}>
          Cancel
        </button>
      </div>
    </div>
  )
}
