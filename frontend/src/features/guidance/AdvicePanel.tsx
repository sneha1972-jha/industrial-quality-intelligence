import type { SucceededAnalysis } from '../../api/analyses'
import { Panel } from '../../components/Panel'
import { GuidanceFacts } from './GuidanceFacts'
import {
  distinctClasses,
  GUIDANCE_VERSION,
  GUIDANCE_WARNING,
  guidanceFor,
  INITIAL_DISPOSITION,
} from './guidance'

/** Advice next to the review form. It never fills in or changes an answer of the reviewer. */
export function AdvicePanel({ analysis }: { analysis: SucceededAnalysis }) {
  const classes = distinctClasses(analysis.detections)
  return (
    <Panel title="Advisory guidance">
      <div className="space-y-4 text-sm">
        <p className="text-muted">
          From the versioned rule set {GUIDANCE_VERSION}, not from the AI model and not from a
          person.
        </p>
        {classes.length > 0 ? (
          <div>
            <p className="text-muted">Suggested first step</p>
            <p className="text-lg font-semibold text-accent">{INITIAL_DISPOSITION}</p>
          </div>
        ) : (
          <p className="font-medium">
            Without findings there is no class-specific guidance. A qualified person must inspect
            the whole image.
          </p>
        )}
        {classes.map((label) => (
          <details key={label} className="rounded border border-line">
            <summary className="min-h-11 cursor-pointer px-4 py-3 font-medium hover:bg-raised focus-visible:outline-2 focus-visible:outline-accent">
              {label}
            </summary>
            <div className="border-t border-line px-4">
              <GuidanceFacts guidance={guidanceFor(label)} />
            </div>
          </details>
        ))}
        <p className="border-l-4 border-accent pl-3 font-medium">{GUIDANCE_WARNING}</p>
        <p className="text-muted">
          Your decision is recorded separately, whether or not it follows this guidance.
        </p>
      </div>
    </Panel>
  )
}
