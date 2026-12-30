import { type QueryClient, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createContext, useContext } from 'react'
import { useNavigate } from 'react-router'

import {
  type Account,
  changePassword,
  fetchAccount,
  logIn,
  logOut,
  type Permission,
} from '../../api/accounts'
import { useNotify } from '../../components/notifications'

const ACCOUNT_KEY = ['account'] as const

/** Remember who is logged in, and forget all data that an earlier person has loaded. */
export function setAccount(queryClient: QueryClient, account: Account | null) {
  queryClient.setQueryData(ACCOUNT_KEY, account)
  queryClient.removeQueries({ predicate: ({ queryKey }) => queryKey[0] !== ACCOUNT_KEY[0] })
}

export const checkAccountAgain = (queryClient: QueryClient) =>
  queryClient.invalidateQueries({ queryKey: ACCOUNT_KEY })

export function useAccountQuery() {
  return useQuery({
    queryKey: ACCOUNT_KEY,
    queryFn: ({ signal }) => fetchAccount(signal),
    // Any other request reports an ended session, so asking again is not necessary.
    staleTime: Infinity,
  })
}

export function useLogin() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: (input: { username: string; password: string }) =>
      logIn(input.username, input.password),
    onSuccess: (account) => setAccount(queryClient, account),
    gcTime: 0, // the password must not stay in memory
  })
}

export function useLogout() {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  return useMutation({
    mutationFn: logOut,
    onSuccess: async () => {
      // The next person on this computer must not start on the page of the last one.
      await navigate('/')
      setAccount(queryClient, null)
    },
  })
}

export function useChangePassword() {
  const queryClient = useQueryClient()
  const notify = useNotify()
  return useMutation({
    mutationFn: (input: { current: string; replacement: string }) =>
      changePassword(input.current, input.replacement),
    onSuccess: (account) => {
      queryClient.setQueryData(ACCOUNT_KEY, account)
      notify('success', 'The password was changed. Other browsers were logged out.')
    },
    gcTime: 0,
  })
}

export const AccountContext = createContext<Account | null>(null)

/** The logged-in person. Only works inside the AccountGate. */
export function useAccount(): Account {
  const account = useContext(AccountContext)
  if (!account) throw new Error('useAccount needs an AccountGate')
  return account
}

export function useCan(permission: Permission): boolean {
  return useAccount().permissions.includes(permission)
}
