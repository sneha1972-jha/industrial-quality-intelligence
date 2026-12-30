import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useRef } from 'react'

import { createReview, fetchReviews, type NewReview } from '../../api/reviews'
import { useNotify } from '../../components/notifications'
import { inspectionKeys } from '../inspections/queries'

export function useReviews(inspectionId: string) {
  return useQuery({
    queryKey: inspectionKeys.reviews(inspectionId),
    queryFn: ({ signal }) => fetchReviews(inspectionId, signal),
  })
}

export function useCreateReview(inspectionId: string) {
  const queryClient = useQueryClient()
  const notify = useNotify()
  const lastRequest = useRef({ id: '', content: '' })

  return useMutation({
    mutationFn: (review: NewReview) => {
      // Trying the same review again keeps its ID, so that the backend cannot save it twice.
      const content = JSON.stringify(review)
      if (lastRequest.current.content !== content) {
        lastRequest.current = { id: crypto.randomUUID(), content }
      }
      return createReview(inspectionId, lastRequest.current.id, review)
    },
    onSuccess: () => {
      lastRequest.current = { id: '', content: '' }
      notify('success', 'The review was saved.')
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: inspectionKeys.all }),
  })
}
