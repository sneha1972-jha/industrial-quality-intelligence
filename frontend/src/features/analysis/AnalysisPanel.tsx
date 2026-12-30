import type { UseQueryResult } from '@tanstack/react-query'

import type { AnalysisList, SucceededAnalysis } from '../../api/analyses'
import { ErrorState } from '../../components/ErrorState'
import { LoadingState } from '../../components/LoadingState'
import { Panel } from '../../components/Panel'
import { primaryButton, secondaryButton } from '../../components/styles'
import { Warning } from '../../components/Warning'
import { formatCount, formatDateTimeWithZone } from '../../format'
import { useQueryError } from '../../hooks/useQueryError'
import { useCan } from '../auth/session'
import { Fact, FactList } from '../inspections/FactList'
import { analysisErrorMessage, formatScore, MODEL_KIND_LABELS, RESULT_WARNINGS } from './labels'
import { useStartAnalysis } from './queries'

interface AnalysisPanelProps {
  inspectionId: string
  query: UseQueryResult<AnalysisList>
}

/** Progress and result of the AI analysis, with the exact model. */
export function AnalysisPanel({ inspectionId, query }: AnalysisPanelProps) {
  const failure = useQueryError(query)

  return (
    <Panel title="AI analysis">
      {failure ? (
        <ErrorState title="The analysis could not be loaded" {...failure} />
      ) : query.data ? (
        <Content inspectionId={inspectionId} list={query.data} />
      ) : (
        <LoadingState label="Loading analysis…" />
      )}
    </Panel>
  )
}

function Content({ inspectionId, list }: { inspectionId: string; list: AnalysisList }) {
  const start = useStartAnalysis(inspectionId)
  const mayStart = useCan('analysis:start')
  const latest = list.items[0]

  if (!list.supported) {
    return (
      <p className="text-sm text-muted">
        The AI model only knows photographs of steel surfaces. A person must inspect this image.
      </p>
    )
  }

  const button = (label: string, className: string, replaces: string | null = null) =>
    list.can_start &&
    mayStart && (
      <button
        type="button"
        // Not disabled, because that would lose keyboard focus.
        aria-disabled={start.isPending}
        onClick={() => !start.isPending && start.mutate(replaces)}
        className={className}
      >
        {start.isPending ? 'Starting…' : label}
      </button>
    )

  if (!latest) {
    return (
      <div className="space-y-4">
        <p className="text-sm text-muted">This image has not been analysed yet.</p>
        {button('Start analysis', primaryButton)}
      </div>
    )
  }
  if (latest.status === 'running') {
    return (
      <div className="space-y-4">
        <p role="status" className="flex items-center gap-3 text-sm">
          <span
            aria-hidden="true"
            className="size-4 shrink-0 rounded-full border-2 border-line-strong border-t-accent motion-safe:animate-spin"
          />
          {list.can_start
            ? 'The analysis takes unusually long. It may have been interrupted.'
            : 'The image is being analysed. This page updates by itself.'}
        </p>
        {button('Start again', secondaryButton)}
      </div>
    )
  }
  if (latest.status === 'failed') {
    return (
      <div className="space-y-4">
        <div role="alert" className="rounded border border-critical/50 bg-critical/10 p-4 text-sm">
          <p className="font-medium text-critical">The analysis failed</p>
          <p className="mt-1">{analysisErrorMessage(latest.error_code)}</p>
        </div>
        {button('Try again', primaryButton)}
      </div>
    )
  }
  return (
    <div className="space-y-4">
      <Summary analysis={latest} />
      {button('Replace test result', secondaryButton, latest.id)}
    </div>
  )
}

function Summary({ analysis }: { analysis: SucceededAnalysis }) {
  const count = analysis.detections.length
  const perClass = new Map<string, number>()
  for (const { class_label } of analysis.detections) {
    perClass.set(class_label, (perClass.get(class_label) ?? 0) + 1)
  }

  return (
    <>
      <Warning>{RESULT_WARNINGS[analysis.model_kind]}</Warning>
      <div>
        <p className="text-2xl font-semibold">
          {count === 0
            ? 'No findings'
            : `${formatCount(count)} possible ${count === 1 ? 'defect' : 'defects'}`}
        </p>
        {count > 0 && (
          <ul className="mt-2 space-y-1 text-sm">
            {[...perClass].map(([label, number]) => (
              <li key={label} className="flex justify-between gap-4">
                <span>{label}</span>
                <span className="tabular-nums">{formatCount(number)}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
      <p className="text-sm text-muted">
        {count === 0
          ? 'This does not prove that the steel is free of defects. A person must decide.'
          : 'Scores only sort the findings. They are not probabilities. A person must decide.'}
      </p>
      <FactList>
        <Fact name="Source">{MODEL_KIND_LABELS[analysis.model_kind]}</Fact>
        <Fact name="Model">{analysis.model_name}</Fact>
        <Fact name="Model version">{analysis.model_version}</Fact>
        <Fact name="Model SHA-256">
          <span className="font-mono text-xs">{analysis.model_sha256}</span>
        </Fact>
        <Fact name="Minimum score">{formatScore(analysis.confidence_threshold)}</Fact>
        <Fact name="Analysed">
          <time dateTime={analysis.finished_at}>
            {formatDateTimeWithZone(analysis.finished_at)}
          </time>
        </Fact>
      </FactList>
    </>
  )
}
