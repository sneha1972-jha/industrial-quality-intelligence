import { useInspectionList } from '../inspections/queries'

/** The newest inspections. The same response also contains the total of all inspections. */
export const useRecentInspections = () => useInspectionList({ limit: 5, offset: 0 })
