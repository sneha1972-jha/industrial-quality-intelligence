import type { Inspection } from '../../api/inspectionTypes'
import { shortId } from '../inspections/labels'

/**
 * Identifies the content of a report. A new analysis or review leads to a new reference.
 *
 * For example "IQIP-1A2B3C4D-5E6F7A8B-R2": inspection, analysis, two reviews.
 */
export function reportReference(
  inspection: Inspection,
  analysisId: string | null,
  reviewCount: number,
): string {
  const analysis = analysisId ? shortId(analysisId) : 'NO-AI'
  return `IQIP-${shortId(inspection.id)}-${analysis}-R${reviewCount}`.toUpperCase()
}
