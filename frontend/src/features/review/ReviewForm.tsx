import { type SubmitEvent, useId, useState } from 'react'

import type { SucceededAnalysis } from '../../api/analyses'
import { errorMessage } from '../../api/errorMessage'
import { type Decision, DECISIONS, type Verdict, VERDICTS } from '../../api/reviews'
import { primaryButton, secondaryButton, textInput } from '../../components/styles'
import { findingName, formatScore } from '../analysis/labels'
import { Choice } from './Choice'
import { DECISION_LABELS, VERDICT_LABELS } from './labels'
import { useCreateReview } from './queries'

interface ReviewFormProps {
  inspectionId: string
  /** The result to review, or null if a person decides without the AI. */
  analysis: SucceededAnalysis | null
  onSelect: (id: string) => void
}

/** Records the decision of a person. Nothing is selected in advance. */
export function ReviewForm({ inspectionId, analysis, onSelect }: ReviewFormProps) {
  const id = useId()
  const create = useCreateReview(inspectionId)
  const [verdicts, setVerdicts] = useState<Record<string, Verdict>>({})
  const [decision, setDecision] = useState<Decision | null>(null)
  const [reviewer, setReviewer] = useState('')
  const [notes, setNotes] = useState('')
  const [showProblems, setShowProblems] = useState(false)

  const detections = analysis?.detections ?? []
  const findings = detections.flatMap(({ id: detection_id }) => {
    const verdict = verdicts[detection_id]
    return verdict ? [{ detection_id, verdict }] : []
  })
  const problems = [
    findings.length < detections.length && 'Accept, reject or flag every finding.',
    decision === null && 'Choose an overall decision.',
    reviewer.trim() === '' && 'Enter your name.',
  ].filter((problem) => problem !== false)

  function submit(event: SubmitEvent) {
    event.preventDefault()
    if (create.isPending) return
    setShowProblems(true)
    if (problems.length > 0 || decision === null) return
    create.mutate(
      {
        analysis_id: analysis?.id ?? null,
        reviewer: reviewer.trim(),
        decision,
        notes: notes.trim() || null,
        findings,
      },
      {
        onSuccess: () => {
          setVerdicts({})
          setDecision(null)
          setNotes('')
          setShowProblems(false)
        },
      },
    )
  }

  return (
    <form aria-label="Human review" onSubmit={submit} className="space-y-6" noValidate>
      {detections.length > 1 && (
        <button
          type="button"
          onClick={() =>
            setVerdicts(Object.fromEntries(detections.map((item) => [item.id, 'confirmed'])))
          }
          className={secondaryButton}
        >
          Accept all findings
        </button>
      )}
      {detections.map((item) => (
        <Choice
          key={item.id}
          legend={`${item.position} · ${item.class_label} ${formatScore(item.confidence)}`}
          label={findingName(item)}
          options={VERDICTS}
          labels={VERDICT_LABELS}
          value={verdicts[item.id] ?? null}
          onChange={(verdict) => setVerdicts({ ...verdicts, [item.id]: verdict })}
          onFocus={() => onSelect(item.id)}
        />
      ))}
      <Choice
        legend="Overall decision"
        label="Overall decision"
        options={DECISIONS}
        labels={DECISION_LABELS}
        value={decision}
        onChange={setDecision}
      />
      <div>
        <label htmlFor={`${id}-reviewer`} className="mb-1 block text-sm font-medium">
          Your name
        </label>
        <input
          id={`${id}-reviewer`}
          value={reviewer}
          onChange={({ target }) => setReviewer(target.value)}
          maxLength={100}
          autoComplete="name"
          aria-describedby={`${id}-reviewer-hint`}
          className={textInput}
        />
        <p id={`${id}-reviewer-hint`} className="mt-1 text-sm text-muted">
          The name is saved as typed. Without a login, nobody verifies it.
        </p>
      </div>
      <div>
        <label htmlFor={`${id}-notes`} className="mb-1 block text-sm font-medium">
          Notes (optional)
        </label>
        <textarea
          id={`${id}-notes`}
          value={notes}
          onChange={({ target }) => setNotes(target.value)}
          maxLength={2000}
          rows={4}
          className={textInput}
        />
      </div>
      {(create.isError || (showProblems && problems.length > 0)) && (
        <div role="alert" className="rounded border border-critical/50 bg-critical/10 p-4 text-sm">
          <p className="font-medium text-critical">The review was not saved</p>
          {problems.length > 0 ? (
            <ul className="mt-1 list-disc pl-5">
              {problems.map((problem) => (
                <li key={problem}>{problem}</li>
              ))}
            </ul>
          ) : (
            <p className="mt-1">{errorMessage(create.error)}</p>
          )}
        </div>
      )}
      <button type="submit" aria-disabled={create.isPending} className={primaryButton}>
        {create.isPending ? 'Saving…' : 'Save review'}
      </button>
    </form>
  )
}
