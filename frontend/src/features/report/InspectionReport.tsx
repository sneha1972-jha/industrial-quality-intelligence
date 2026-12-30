import { useRef, useState } from 'react'

import { errorMessage } from '../../api/errorMessage'
import { recordExport } from '../../api/reports'
import { ErrorState } from '../../components/ErrorState'
import { LoadingState } from '../../components/LoadingState'
import { useNotify } from '../../components/notifications'
import { primaryButton } from '../../components/styles'
import { useQueryError } from '../../hooks/useQueryError'
import { printReport } from './printReport'
import { useReport } from './queries'
import { ReportDocument } from './ReportDocument'

/** Loads everything first, because a report with missing parts would be misleading. */
export function InspectionReport({ inspectionId }: { inspectionId: string }) {
  const query = useReport(inspectionId)
  const failure = useQueryError(query)
  const notify = useNotify()
  const element = useRef<HTMLElement>(null)
  const [isPreparing, setIsPreparing] = useState(false)

  if (failure) return <ErrorState title="The report could not be created" {...failure} />
  if (!query.data) return <LoadingState label="Creating report…" />
  const report = query.data

  async function print() {
    if (!element.current || isPreparing) return
    setIsPreparing(true)
    try {
      await recordExport(inspectionId, report.reference)
      await printReport(element.current, report.reference)
    } catch (error) {
      notify('error', `The report was not exported. ${errorMessage(error)}`)
    } finally {
      setIsPreparing(false)
    }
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
          {isPreparing ? 'Preparing…' : 'Print / Save as PDF'}
        </button>
        <p className="text-sm text-muted">
          To get a file, choose “Save as PDF” as the printer in the dialog of your browser. The
          audit log records this export.
        </p>
      </div>
      <ReportDocument ref={element} report={report} />
    </>
  )
}
