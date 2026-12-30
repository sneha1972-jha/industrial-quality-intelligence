import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import {
  changeUser,
  createUser,
  fetchUsers,
  type NewUser,
  resetPassword,
  revokeSessions,
  type UserChanges,
} from '../../api/users'
import { useNotify } from '../../components/notifications'

const USERS_KEY = ['users'] as const
export const USERS_PER_PAGE = 50

export function useUsers(page: number) {
  return useQuery({
    queryKey: [...USERS_KEY, page],
    queryFn: ({ signal }) => fetchUsers(USERS_PER_PAGE, (page - 1) * USERS_PER_PAGE, signal),
    placeholderData: keepPreviousData,
  })
}

function useRefreshUsers() {
  const queryClient = useQueryClient()
  return () => queryClient.invalidateQueries({ queryKey: USERS_KEY })
}

export function useCreateUser() {
  const refresh = useRefreshUsers()
  return useMutation({
    mutationFn: (user: NewUser) => createUser(user),
    onSettled: refresh,
    gcTime: 0, // the answer contains the temporary password
  })
}

export function useChangeUser(id: string) {
  const refresh = useRefreshUsers()
  const notify = useNotify()
  return useMutation({
    mutationFn: (changes: UserChanges) => changeUser(id, changes),
    onSuccess: (user) => notify('success', `The account ${user.username} was changed.`),
    onSettled: refresh,
  })
}

export function useResetPassword(id: string) {
  const refresh = useRefreshUsers()
  return useMutation({ mutationFn: () => resetPassword(id), onSettled: refresh, gcTime: 0 })
}

export function useRevokeSessions(id: string) {
  const notify = useNotify()
  return useMutation({
    mutationFn: () => revokeSessions(id),
    onSuccess: ({ revoked }) => notify('success', `Ended sessions: ${revoked}`),
  })
}
