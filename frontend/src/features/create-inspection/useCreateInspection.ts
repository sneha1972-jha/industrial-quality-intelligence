import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'

import { createInspection, type NewInspection } from '../../api/inspections'
import { useNotify } from '../../components/notifications'
import { shortId } from '../inspections/labels'
import { inspectionKeys } from '../inspections/queries'
import { describeFailure } from './formErrors'

/** Creates an inspection. `progress` is the uploaded fraction from 0 to 1. */
export function useCreateInspection() {
  const queryClient = useQueryClient()
  const notify = useNotify()
  const [progress, setProgress] = useState(0)

  const mutation = useMutation({
    mutationFn: (inspection: NewInspection) => {
      setProgress(0)
      return createInspection(inspection, setProgress)
    },
    // These also run if the user has already opened another page.
    onSuccess: (created) => {
      notify('success', `Inspection ${shortId(created.id)} was created.`)
      queryClient.setQueryData(inspectionKeys.detail(created.id), created)
    },
    onError: (error) => {
      const { title, advice } = describeFailure(error)
      notify('error', `${title}. ${advice}`)
    },
    // Also after a failure: a broken connection does not prove that nothing was saved.
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: inspectionKeys.all })
    },
  })

  return { ...mutation, progress }
}
