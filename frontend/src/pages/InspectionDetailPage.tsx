import { Link, useParams } from 'react-router'

import { ApiError } from '../api/client'
import type { Inspection } from '../api/inspectionTypes'
import { EmptyState } from '../components/EmptyState'
import { ErrorState } from '../components/ErrorState'
import { LoadingState } from '../components/LoadingState'
import { PageHeader } from '../components/PageHeader'
import { Panel } from '../components/Panel'
import { textLink } from '../components/styles'
import { Fact, FactList } from '../features/inspections/FactList'
import { InspectionImageView } from '../features/inspections/InspectionImageView'
import {
  IMAGING_METHOD_LABELS,
  shortId,
  STAGE_LABELS,
  TARGET_LABELS,
} from '../features/inspections/labels'
import { useInspection } from '../features/inspections/queries'
import { StatusBadge } from '../features/inspections/StatusBadge'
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
      <p className="mb-4 text-sm">
        <Link to="/inspections" className={textLink}>
          All inspections
        </Link>
      </p>
      <PageHeader title={`Inspection ${shortId(inspectionId)}`} />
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
  return <Facts inspection={query.data} />
}

function Facts({ inspection }: { inspection: Inspection }) {
  return (
    <div className="grid items-start gap-6 lg:grid-cols-[3fr_2fr]">
      <Panel title={inspection.images.length > 1 ? 'Images' : 'Image'}>
        {inspection.images.length === 0 ? (
          <EmptyState title="This inspection has no image" />
        ) : (
          <div className="space-y-10">
            {inspection.images.map((image) => (
              <InspectionImageView key={image.id} image={image} />
            ))}
          </div>
        )}
      </Panel>
      <Panel title="Details">
        <FactList>
          <Fact name="Status">
            <StatusBadge status={inspection.status} />
          </Fact>
          <Fact name="Inspection ID">
            <span className="font-mono">{inspection.id}</span>
          </Fact>
          <Fact name="Target">{TARGET_LABELS[inspection.target]}</Fact>
          <Fact name="Imaging method">{IMAGING_METHOD_LABELS[inspection.imaging_method]}</Fact>
          <Fact name="Inspection stage">{STAGE_LABELS[inspection.stage]}</Fact>
          <Fact name="Batch reference">{inspection.batch_reference ?? 'None'}</Fact>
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
    </div>
  )
}
