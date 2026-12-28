import { createContext, type ReactNode, useCallback, useContext, useEffect, useState } from 'react'

const SUCCESS_VISIBLE_MS = 8000

interface Notification {
  id: number
  kind: 'success' | 'error'
  message: string
}

type Notify = (kind: Notification['kind'], message: string) => void

const NotificationContext = createContext<Notify | null>(null)

/** Returns a function that shows a short message above every page. */
export function useNotify(): Notify {
  const notify = useContext(NotificationContext)
  if (!notify) throw new Error('useNotify needs a NotificationProvider')
  return notify
}

let nextId = 0

export function NotificationProvider({ children }: { children: ReactNode }) {
  const [notifications, setNotifications] = useState<Notification[]>([])

  const notify = useCallback<Notify>((kind, message) => {
    nextId += 1
    const added = { id: nextId, kind, message }
    // Keep only the newest few, so that they never cover the page.
    setNotifications((current) => [...current.slice(-2), added])
  }, [])

  const dismiss = useCallback((id: number) => {
    setNotifications((current) => current.filter((item) => item.id !== id))
  }, [])

  return (
    <NotificationContext value={notify}>
      {children}
      {/* This region always exists, because screen readers only announce changes inside it. */}
      <section
        aria-label="Notifications"
        aria-live="polite"
        className="fixed right-4 bottom-4 z-10 flex w-80 max-w-[calc(100vw-2rem)] flex-col gap-2"
      >
        {notifications.map((item) => (
          <Toast key={item.id} notification={item} onDismiss={dismiss} />
        ))}
      </section>
    </NotificationContext>
  )
}

interface ToastProps {
  notification: Notification
  onDismiss: (id: number) => void
}

function Toast({ notification: { id, kind, message }, onDismiss }: ToastProps) {
  useEffect(() => {
    // Errors stay until they are dismissed, so that nobody misses them.
    if (kind === 'error') return
    const timer = setTimeout(() => onDismiss(id), SUCCESS_VISIBLE_MS)
    return () => clearTimeout(timer)
  }, [id, kind, onDismiss])

  const color = kind === 'success' ? 'border-emerald-700' : 'border-red-700'
  return (
    <div
      className={`flex items-start justify-between gap-3 rounded border-l-4 bg-slate-900 p-4 text-sm text-white shadow-lg ${color}`}
    >
      <p>{message}</p>
      <button
        type="button"
        aria-label="Dismiss notification"
        onClick={() => onDismiss(id)}
        className="-m-1 rounded p-1 leading-none hover:bg-slate-700 focus-visible:outline-2 focus-visible:outline-white"
      >
        <span aria-hidden="true">✕</span>
      </button>
    </div>
  )
}
