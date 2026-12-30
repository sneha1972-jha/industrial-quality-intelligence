import type { UseQueryResult } from '@tanstack/react-query'
import { useRef, useState } from 'react'

import type { AnalysisList } from '../../api/analyses'
import type { Inspection } from '../../api/inspectionTypes'
import { ErrorState } from '../../components/ErrorState'
import { LoadingState } from '../../components/LoadingState'
import { primaryButton } from '../../components/styles'
import { useQueryError } from '../../hooks/useQueryError'
import { useReviews } from '../review/queries'
import { printReport } from './printReport'
import { ReportDocument } from './ReportDocument'
import { reportReference } from './reportReference'

interface InspectionReportProps {
  inspection: Inspection
  analyses: UseQueryResult<AnalysisList>
}

/** Loads everything first, because a report with missing parts would be misleading. */
export function InspectionReport({ inspection, analyses }: InspectionReportProps) {
  const reviews = useReviews(inspection.id)
  const analysesFailure = useQueryError(analyses)
  const reviewsFailure = useQueryError(reviews)
  const report = useRef<HTMLElement>(null)
  const [isPreparing, setIsPreparing] = useState(false)

  const failure = analysesFailure ?? reviewsFailure
  if (failure) return <ErrorState title="The report could not be created" {...failure} />
  if (!analyses.data || !reviews.data) return <LoadingState label="Creating report…" />

  const latest = analyses.data.items[0]
  const analysis = latest?.status === 'succeeded' ? latest : null
  const reference = reportReference(inspection, analysis?.id ?? null, reviews.data.items.length)

  async function print() {
    if (!report.current || isPreparing) return
    setIsPreparing(true)
    await printReport(report.current, reference)
    setIsPreparing(false)
  }

  return (
    <>
      <div className="mb-6 flex flex-wrap items-center gap-4 print:hidden">
        <button
          type="button"
          aria-disabled={isPreparing}
          onClick={() => void print()}
          className={primaryButton}
        >
          {isPreparing ? 'Loading images…' : 'Print / Save as PDF'}
        </button>
        <p className="text-sm text-muted">
          To get a file, choose “Save as PDF” as the printer in the dialog of your browser.
        </p>
      </div>
      <ReportDocument
        ref={report}
        reference={reference}
        inspection={inspection}
        analyses={analyses.data}
        reviews={reviews.data.items}
      />
    </>
  )
}
