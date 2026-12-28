import { PageHeader } from '../components/PageHeader'
import { CreateInspectionForm } from '../features/create-inspection/CreateInspectionForm'

export function NewInspectionPage() {
  return (
    <>
      <PageHeader
        title="New inspection"
        description="Records one image. Inspections cannot be changed or deleted afterwards."
      />
      <CreateInspectionForm />
    </>
  )
}
