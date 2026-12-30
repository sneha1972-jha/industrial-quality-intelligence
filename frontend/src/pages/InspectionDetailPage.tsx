import { type ReactNode, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router'

import type { SucceededAnalysis } from '../api/analyses'
import { ApiError } from '../api/client'
import type { Inspection, InspectionImage } from '../api/inspectionTypes'
import { EmptyState } from '../components/EmptyState'
import { ErrorState } from '../components/ErrorState'
import { LoadingState } from '../components/LoadingState'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { textLink } from '../components/styles'
import { Warning } from '../components/Warning'
import { AnalysisPanel } from '../features/analysis/AnalysisPanel'
import { FindingList } from '../features/analysis/FindingList'
import { FindingOverlay } from '../features/analysis/FindingOverlay'
import type { Size } from '../features/analysis/geometry'
import { RESULT_WARNINGS } from '../features/analysis/labels'
import { useAnalyses } from '../features/analysis/queries'
import { AdvicePanel } from '../features/guidance/AdvicePanel'
import { Allowed } from '../features/auth/AccountGate'
import { useCan } from '../features/auth/session'
import { Fact, FactList } from '../features/inspections/FactList'
import { ImageFacts, InspectionImageView } from '../features/inspections/InspectionImageView'
import {
  IMAGING_METHOD_LABELS,
  shortId,
  STAGE_LABELS,
  TARGET_LABELS,
} from '../features/inspections/labels'
import { useInspection } from '../features/inspections/queries'
import { ReviewBadge, StatusBadge } from '../features/inspections/StatusBadge'
import { InspectionReport } from '../features/report/InspectionReport'
import { ReviewForm } from '../features/review/ReviewForm'
import { ReviewHistory } from '../features/review/ReviewHistory'
import { formatDateTimeWithZone } from '../format'
import { useQueryError } from '../hooks/useQueryError'

/** The backend answers 404 for an unknown ID and 422 for one that is not a UUID. */
function isUnknownInspection(error: unknown): boolean {
  return error instanceof ApiError && (error.status === 404 || error.status === 422)
}

export function InspectionDetailPage() {
  const { inspectionId = '' } = useParams()
  return (
    <>
      <div className="print:hidden">
        <p className="mb-4 text-sm">
          <Link to="/inspections" className={textLink}>
            All inspections
          </Link>
        </p>
        <PageHeader title={`Inspection ${shortId(inspectionId)}`} />
      </div>
      {/* The key starts afresh when the address changes to another inspection. */}
      <InspectionDetail key={inspectionId} id={inspectionId} />
    </>
  )
}

function InspectionDetail({ id }: { id: string }) {
  const query = useInspection(id)
  const failure = useQueryError(query)

  if (failure) {
    return isUnknownInspection(failure.error) ? (
      <EmptyState title="Inspection not found">
        No inspection has this ID. Check the address or open the inspection list.
      </EmptyState>
    ) : (
      <ErrorState title="The inspection could not be loaded" {...failure} />
    )
  }
  if (!query.data) {
    return <LoadingState label="Loading inspection…" />
  }
  return <Content inspection={query.data} />
}

function Content({ inspection }: { inspection: Inspection }) {
  const [parameters] = useSearchParams()
  const query = useAnalyses(inspection.id)
  const [chosenId, setSelectedId] = useState<string | null>(null)
  const mayReport = useCan('report:create')
  const mayReview = useCan('review:create')
  const showReport = parameters.get('view') === 'report'
  const latest = query.data?.items[0]
  // Only the newest result counts. Older ones stay in the backend for traceability.
  const analysis = latest?.status === 'succeeded' ? latest : null
  // A new result starts with its first finding, so that its evidence is visible at once.
  const selectedId =
    analysis?.detections.find(({ id }) => id === chosenId)?.id ??
    analysis?.detections[0]?.id ??
    null

  return (
    <>
      {(mayReport || showReport) && <ViewSwitch showReport={showReport} />}
      {showReport && (
        <Allowed permission="report:create">
          <InspectionReport inspectionId={inspection.id} />
        </Allowed>
      )}
      {/* Hidden instead of removed, so that a review in progress is not lost. */}
      <div hidden={showReport}>
        <div className="grid items-start gap-6 lg:grid-cols-[3fr_2fr]">
          <div className="grid min-w-0 gap-6">
            <Panel title={inspection.images.length > 1 ? 'Images' : 'Image'}>
              {inspection.images.length === 0 ? (
                <EmptyState title="This inspection has no image" />
              ) : (
                <div className="space-y-10">
                  {inspection.images.map((image) => (
                    <AnalysedImage
                      key={image.id}
                      image={image}
                      analysis={analysis?.image_id === image.id ? analysis : null}
                      selectedId={selectedId}
                      onSelect={setSelectedId}
                    />
                  ))}
                </div>
              )}
            </Panel>
            {analysis && (
              <Panel title="Findings">
                <FindingList analysis={analysis} selectedId={selectedId} onSelect={setSelectedId} />
              </Panel>
            )}
            {inspection.images.map((image) => (
              <Panel key={image.id} title="Image file">
                <ImageFacts image={image} />
              </Panel>
            ))}
          </div>
          <div className="grid min-w-0 gap-6">
            <AnalysisPanel inspectionId={inspection.id} query={query} />
            {analysis && <AdvicePanel analysis={analysis} />}
            <Panel title="Human review">
              {!mayReview ? (
                <p className="text-sm text-muted">Only quality reviewers can record a decision.</p>
              ) : latest?.status === 'running' ? (
                <p className="text-sm text-muted">
                  A review is possible when the analysis is finished.
                </p>
              ) : query.data ? (
                <ReviewForm
                  // A new result needs a new review, so earlier answers must not remain.
                  key={analysis?.id ?? 'no analysis'}
                  inspectionId={inspection.id}
                  analysis={analysis}
                  onSelect={setSelectedId}
                />
              ) : (
                <p className="text-sm text-muted">
                  A review is possible when the analysis is loaded.
                </p>
              )}
            </Panel>
            <Panel title="Review history">
              <ReviewHistory inspectionId={inspection.id} analyses={query.data?.items ?? []} />
            </Panel>
            <Details inspection={inspection} />
          </div>
        </div>
      </div>
    </>
  )
}

function ViewSwitch({ showReport }: { showReport: boolean }) {
  const views = [
    { address: '?', label: 'Inspection', isCurrent: !showReport },
    { address: '?view=report', label: 'Report', isCurrent: showReport },
  ]
  return (
    <nav aria-label="Views" className="mb-6 flex gap-1 border-b border-line print:hidden">
      {views.map(({ address, label, isCurrent }) => (
        <Link
          key={label}
          to={address}
          aria-current={isCurrent ? 'page' : undefined}
          className="-mb-px border-b-2 border-transparent px-4 py-3 text-sm font-medium text-muted hover:text-ink focus-visible:outline-2 focus-visible:-outline-offset-4 focus-visible:outline-ink aria-[current=page]:border-accent aria-[current=page]:text-ink"
        >
          {label}
        </Link>
      ))}
    </nav>
  )
}

interface AnalysedImageProps {
  image: InspectionImage
  analysis: SucceededAnalysis | null
  selectedId: string | null
  onSelect: (id: string) => void
}

function AnalysedImage({ image, analysis, selectedId, onSelect }: AnalysedImageProps) {
  const [showFindings, setShowFindings] = useState(true)

  function overlay(size: Size): ReactNode {
    if (!analysis || !showFindings) return null
    if (size.width !== analysis.image_width || size.height !== analysis.image_height) {
      // Boxes at a wrong position would be worse than none.
      return (
        <p role="alert" className="absolute inset-x-0 top-0 bg-canvas/90 p-3 text-sm text-critical">
          The findings cannot be drawn, because this browser shows the image in another size or
          rotation than the one that was analysed.
        </p>
      )
    }
    return <FindingOverlay analysis={analysis} selectedId={selectedId} onSelect={onSelect} />
  }

  return (
    <div className="space-y-4">
      {analysis && <Warning>{RESULT_WARNINGS[analysis.model_kind]}</Warning>}
      {analysis && analysis.detections.length > 0 && (
        <label className="flex w-fit cursor-pointer items-center gap-2 text-sm">
          <input
            type="checkbox"
            checked={showFindings}
            onChange={({ target }) => setShowFindings(target.checked)}
            className="size-4 accent-accent"
          />
          Show findings on the image
        </label>
      )}
      <InspectionImageView image={image} overlay={overlay} />
    </div>
  )
}

function Details({ inspection }: { inspection: Inspection }) {
  return (
    <Panel title="Details">
      <FactList>
        <Fact name="Status">
          <StatusBadge status={inspection.status} />
        </Fact>
        <Fact name="Human review">
          <ReviewBadge status={inspection.review_status} />
        </Fact>
        <Fact name="Inspection ID">
          <span className="font-mono">{inspection.id}</span>
        </Fact>
        <Fact name="Target">{TARGET_LABELS[inspection.target]}</Fact>
        <Fact name="Imaging method">{IMAGING_METHOD_LABELS[inspection.imaging_method]}</Fact>
        <Fact name="Inspection stage">{STAGE_LABELS[inspection.stage]}</Fact>
        <Fact name="Batch reference">{inspection.batch_reference ?? 'None'}</Fact>
        <Fact name="Created by">{inspection.created_by ?? 'Not recorded'}</Fact>
        <Fact name="Created">
          <time dateTime={inspection.created_at}>
            {formatDateTimeWithZone(inspection.created_at)}
          </time>
        </Fact>
        <Fact name="Updated">
          <time dateTime={inspection.updated_at}>
            {formatDateTimeWithZone(inspection.updated_at)}
          </time>
        </Fact>
      </FactList>
    </Panel>
  )
}
