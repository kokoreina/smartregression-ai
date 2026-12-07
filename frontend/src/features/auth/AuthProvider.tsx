import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { accountApi, AccountError, clearAuthClient, type CurrentUser } from './authClient'
import { AuthContext, type SessionState } from './authContext'
import {
  broadcastAuthEvent,
  clearOAuthPending,
  clearTabSession,
  getTabSessionUserId,
  hasOAuthPending,
  isEmbeddedInFrame,
  setTabSessionUserId,
  subscribeAuthEvents,
} from './tabSession'

const REVALIDATE_INTERVAL_MS = 15_000

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<SessionState>({ kind: 'loading' })
  const sequence = useRef(0)
  const mounted = useRef(false)
  const lastValidatedAt = useRef(0)

  const clearLocal = useCallback(() => {
    ++sequence.current
    clearTabSession()
    clearAuthClient()
    setState({ kind: 'guest' })
  }, [])

  const clear = useCallback(() => {
    clearLocal()
    broadcastAuthEvent('logout')
  }, [clearLocal])

  const accept = useCallback((user: CurrentUser) => {
    if (isEmbeddedInFrame()) {
      clearLocal()
      return
    }
    ++sequence.current
    const previousUserId = getTabSessionUserId()
    setTabSessionUserId(user.id)
    lastValidatedAt.current = Date.now()
    if (previousUserId !== user.id) {
      broadcastAuthEvent('session-replaced')
    }
    setState({ kind: 'user', user })
  }, [clearLocal])

  const refresh = useCallback(() => {
    const current = ++sequence.current
    if (isEmbeddedInFrame()) {
      clearTabSession()
      clearAuthClient()
      if (mounted.current && current === sequence.current) setState({ kind: 'guest' })
      return Promise.resolve()
    }
    const expectedUserId = getTabSessionUserId()
    const fromOAuth = hasOAuthPending()
    if (!expectedUserId && !fromOAuth) {
      clearAuthClient()
      if (mounted.current && current === sequence.current) setState({ kind: 'guest' })
      return Promise.resolve()
    }
    return accountApi.me().then(user => {
      if (!mounted.current || current !== sequence.current) return
      if (expectedUserId && user.id !== expectedUserId) {
        clearTabSession()
        clearAuthClient()
        setState({ kind: 'guest' })
        return
      }
      setTabSessionUserId(user.id)
      clearOAuthPending()
      lastValidatedAt.current = Date.now()
      if (fromOAuth) {
        broadcastAuthEvent('session-replaced')
      }
      setState({ kind: 'user', user })
    }).catch((error: unknown) => {
      if (!mounted.current || current !== sequence.current) return
      if (error instanceof AccountError && error.status === 401) {
        clearTabSession()
        clearAuthClient()
        setState({ kind: 'guest' })
        return
      }
      setState({ kind: 'unavailable', message: error instanceof Error ? error.message : 'Không đọc được phiên.' })
    })
  }, [])

  useEffect(() => {
    mounted.current = true
    void refresh()
    const onExpired = () => clear()
    const onPageShow = (event: PageTransitionEvent) => {
      if (event.persisted) void refresh()
    }
    const onVisibilityChange = () => {
      if (document.visibilityState !== 'visible') return
      if (!getTabSessionUserId()) return
      if (Date.now() - lastValidatedAt.current < REVALIDATE_INTERVAL_MS) return
      void refresh()
    }
    const unsubscribe = subscribeAuthEvents(() => clearLocal())
    window.addEventListener('sr:session-expired', onExpired)
    window.addEventListener('pageshow', onPageShow)
    document.addEventListener('visibilitychange', onVisibilityChange)
    return () => {
      mounted.current = false
      unsubscribe()
      window.removeEventListener('sr:session-expired', onExpired)
      window.removeEventListener('pageshow', onPageShow)
      document.removeEventListener('visibilitychange', onVisibilityChange)
    }
  }, [refresh, clear, clearLocal])

  return <AuthContext.Provider value={{ state, clear, accept, refresh }}>{children}</AuthContext.Provider>
}
