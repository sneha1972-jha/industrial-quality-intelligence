import type { Ref } from 'react'

import type { AnalysisList, SucceededAnalysis } from '../../api/analyses'
import type { Inspection } from '../../api/inspectionTypes'
import type { Report } from '../../api/reports'
import type { Review } from '../../api/reviews'
import { Warning } from '../../components/Warning'
import { formatCount, formatDateTimeWithZone } from '../../format'
import { FindingOverlay } from '../analysis/FindingOverlay'
import {
  analysisErrorMessage,
  formatScore,
  MODEL_KIND_LABELS,
  RESULT_WARNINGS,
} from '../analysis/labels'
import { GuidanceFacts } from '../guidance/GuidanceFacts'
import {
  DISPOSITION_PATHS,
  distinctClasses,
  GUIDANCE_VERSION,
  GUIDANCE_WARNING,
  guidanceFor,
  INITIAL_DISPOSITION,
  LIMITATIONS,
} from '../guidance/guidance'
import { Fact, FactList } from '../inspections/FactList'
import { ImageFacts, InspectionImageView } from '../inspections/InspectionImageView'
import { IMAGING_METHOD_LABELS, STAGE_LABELS, TARGET_LABELS } from '../inspections/labels'
import { ReviewBadge } from '../inspections/StatusBadge'
import { HumanDecision } from './HumanDecision'
import { ReportFinding } from './ReportFinding'
import { ReportSection } from './ReportSection'

interface ReportDocumentProps {
  ref: Ref<HTMLElement>
  report: Report
}

/** The report itself. It only shows stored data and the rule set, and changes nothing. */
export function ReportDocument({ ref, report }: ReportDocumentProps) {
  const { reference, inspection, analyses } = report
  const reviews = report.reviews.items
  const latest = analyses.items[0]
  const analysis = latest?.status === 'succeeded' ? latest : null

  return (
    <article
      ref={ref}
      aria-label="Inspection report"
      className="rounded border border-line border-t-4 border-t-accent bg-surface print:border-x-0 print:border-b-0"
    >
      <header className="flex flex-wrap items-start justify-between gap-4 p-6 print:px-0 print:py-4">
        <div>
          <p className="text-sm text-muted">Industrial Quality Intelligence Platform</p>
          <h2 className="text-2xl font-semibold">Visual inspection report</h2>
          <p className="mt-1 font-mono text-sm">{reference}</p>
        </div>
        <div className="text-sm sm:text-right">
          <p className="mb-1 text-muted">Human review</p>
          <ReviewBadge status={inspection.review_status} />
        </div>
      </header>

      <ReportSection title="1. Inspection">
        <FactList>
          <Fact name="Inspection ID">
            <span className="font-mono">{inspection.id}</span>
          </Fact>
          <Fact name="Batch reference">{inspection.batch_reference ?? 'None'}</Fact>
          <Fact name="Inspection date">{formatDateTimeWithZone(inspection.created_at)}</Fact>
          <Fact name="Inspected by">{inspection.created_by ?? 'Not recorded'}</Fact>
          <Fact name="Target">{TARGET_LABELS[inspection.target]}</Fact>
          <Fact name="Imaging method">{IMAGING_METHOD_LABELS[inspection.imaging_method]}</Fact>
          <Fact name="Inspection stage">{STAGE_LABELS[inspection.stage]}</Fact>
          <Fact name="Report created">{formatDateTimeWithZone(report.created_at)}</Fact>
          <Fact name="Created by">{report.created_by}</Fact>
        </FactList>
      </ReportSection>

      <ReportSection title="2. Original image" source="Uploaded or captured">
        {inspection.images.length === 0 && <p className="text-sm">There is no image.</p>}
        {inspection.images.map((image) => (
          <div key={image.id} className="space-y-4">
            <InspectionImageView image={image} />
            <ImageFacts image={image} />
          </div>
        ))}
      </ReportSection>

      <ReportSection title="3. AI findings" source="From the AI model">
        {analysis ? (
          <AiFindings analysis={analysis} inspection={inspection} latestReview={reviews[0]} />
        ) : (
          <p className="text-sm">{withoutResult(analyses)}</p>
        )}
      </ReportSection>

      <ReportSection title="4. Advisory guidance" source={`From rule set ${GUIDANCE_VERSION}`}>
        <Advice classes={distinctClasses(analysis?.detections ?? [])} />
      </ReportSection>

      <ReportSection title="5. Human decision" source="From people">
        <HumanDecision
          reviews={reviews}
          analyses={analyses.items}
          analysisId={analysis?.id ?? null}
        />
      </ReportSection>

      <ReportSection title="6. Limitations">
        <ul className="list-disc space-y-2 pl-5 text-sm">
          {LIMITATIONS.map((text) => (
            <li key={text}>{text}</li>
          ))}
        </ul>
        <p className="mt-4 rounded border border-critical/50 bg-critical/10 p-4 text-sm font-medium print:break-inside-avoid">
          Human review is mandatory. This report does not release, reject or scrap a part and is no
          certificate of conformity.
        </p>
      </ReportSection>
    </article>
  )
}

function withoutResult({ supported, items: [latest] }: AnalysisList): string {
  if (!supported) {
    return 'The AI model only supports photographs of steel surfaces. A person must inspect this image.'
  }
  if (latest?.status === 'running') return 'The AI analysis is not finished.'
  if (latest?.status === 'failed') {
    return `The last AI analysis failed. ${analysisErrorMessage(latest.error_code)}`
  }
  return 'The image has not been analysed.'
}

interface AiFindingsProps {
  analysis: SucceededAnalysis
  inspection: Inspection
  latestReview: Review | undefined
}

function AiFindings({ analysis, inspection, latestReview }: AiFindingsProps) {
  const count = analysis.detections.length
  const image = inspection.images.find(({ id }) => id === analysis.image_id)

  return (
    <div className="space-y-6">
      <Warning>{RESULT_WARNINGS[analysis.model_kind]}</Warning>
      <p className="text-xl font-semibold">Possible findings: {formatCount(count)}</p>
      {count === 0 && (
        <p className="rounded border border-critical/50 bg-critical/10 p-4 text-sm font-medium">
          The model reported nothing. That is no proof of defect-free material. A person must
          inspect the whole image.
        </p>
      )}
      <FactList>
        <Fact name="Source">{MODEL_KIND_LABELS[analysis.model_kind]}</Fact>
        <Fact name="Model">
          {analysis.model_name}, version {analysis.model_version}
        </Fact>
        <Fact name="Model SHA-256">
          <span className="font-mono text-xs">{analysis.model_sha256}</span>
        </Fact>
        <Fact name="Minimum score">{formatScore(analysis.confidence_threshold)}</Fact>
        <Fact name="Analysed">{formatDateTimeWithZone(analysis.finished_at)}</Fact>
      </FactList>
      {image && count > 0 && (
        <figure className="print:break-inside-avoid">
          <InspectionImageView
            image={image}
            overlay={(size) =>
              size.width === analysis.image_width && size.height === analysis.image_height ? (
                <FindingOverlay analysis={analysis} selectedId={null} />
              ) : (
                <p
                  role="alert"
                  className="absolute inset-x-0 top-0 bg-canvas/90 p-3 text-sm text-critical"
                >
                  The findings cannot be drawn, because the image has another size or rotation than
                  the one that was analysed.
                </p>
              )
            }
          />
          <figcaption className="mt-2 text-sm text-muted">
            Original image with every finding of the model
          </figcaption>
        </figure>
      )}
      {analysis.detections.map((item) => (
        <ReportFinding
          key={item.id}
          item={item}
          analysis={analysis}
          verdict={
            latestReview?.findings.find(({ detection_id }) => detection_id === item.id)?.verdict
          }
        />
      ))}
      <p className="text-sm text-muted">
        Scores only sort the findings. They are not probabilities. Positions start at the top left
        corner of the image and are given in pixels, not in physical units.
      </p>
    </div>
  )
}

function Advice({ classes }: { classes: string[] }) {
  return (
    <div className="space-y-6 text-sm">
      <p className="rounded border border-l-4 border-accent/60 border-l-accent bg-accent/10 px-4 py-3 font-medium">
        {GUIDANCE_WARNING}
      </p>
      <div>
        <p className="text-muted">Suggested initial disposition</p>
        <p className="text-lg font-semibold">
          {classes.length > 0
            ? INITIAL_DISPOSITION
            : 'None. A qualified person must inspect the whole image.'}
        </p>
      </div>
      {classes.length > 0 && (
        <div className="print:break-inside-avoid">
          <h4 className="mb-2 font-semibold">Suggested next inspection steps</h4>
          <ol className="list-decimal space-y-2 pl-5">
            <li>Keep the part on hold until a qualified person has reviewed every finding.</li>
            {classes.map((label) => (
              <li key={label}>
                <span className="font-medium">{label}:</span> {guidanceFor(label).nextStep}
              </li>
            ))}
          </ol>
        </div>
      )}
      <div className="print:break-inside-avoid">
        <h4 className="mb-2 font-semibold">Possible paths for the responsible reviewer</h4>
        <ul className="list-disc space-y-1 pl-5">
          {DISPOSITION_PATHS.map((path) => (
            <li key={path}>{path}</li>
          ))}
        </ul>
        <p className="mt-2 text-muted">The order is no ranking, and none of them is recommended.</p>
      </div>
      {classes.map((label) => (
        <section
          key={label}
          aria-label={`Guidance for ${label}`}
          className="rounded border border-line p-4 print:break-inside-avoid"
        >
          <h4 className="font-semibold">{label}</h4>
          <GuidanceFacts guidance={guidanceFor(label)} />
        </section>
      ))}
    </div>
  )
}
