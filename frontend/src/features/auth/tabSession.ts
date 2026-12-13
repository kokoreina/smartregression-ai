/** Per-tab session boundary, iframe guard, cross-tab logout sync, and OAuth URL validation. */

const TAB_SESSION_KEY = 'sr.tab.session.v1'
const TAB_OAUTH_KEY = 'sr.tab.oauth.v1'
const SYNC_CHANNEL_NAME = 'sr.auth.sync.v1'
const SYNC_STORAGE_KEY = 'sr.auth.sync.event.v1'
const OAUTH_PENDING_TTL_MS = 10 * 60 * 1000

export type AuthSyncEvent = 'logout' | 'session-replaced' | 'email-verified'

const TAB_INSTANCE_ID = (() => {
  try {
    if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
      return crypto.randomUUID()
    }
  } catch { /* fallback below */ }
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`
})()

let memoryTabUserId: string | null = null

export function isEmbeddedInFrame(): boolean {
  try {
    return typeof window !== 'undefined' && typeof window.top !== 'undefined' && window.top !== window.self
  } catch {
    // Cross-origin access to window.top throws SecurityError when framed.
    return true
  }
}

export function getTabSessionUserId(): string | null {
  try {
    if (typeof window !== 'undefined' && window.sessionStorage) {
      const stored = window.sessionStorage.getItem(TAB_SESSION_KEY)
      if (stored && stored.trim()) {
        memoryTabUserId = stored
        return stored
      }
      // If sessionStorage is readable and empty, this is a fresh/unauthorized tab.
      memoryTabUserId = null
      return null
    }
  } catch { /* fall back to in-memory tab marker when storage is blocked */ }
  return memoryTabUserId
}

export function setTabSessionUserId(userId: string): void {
  memoryTabUserId = userId
  try {
    if (typeof window !== 'undefined' && window.sessionStorage) {
      window.sessionStorage.setItem(TAB_SESSION_KEY, userId)
    }
  } catch { /* ignore private-mode storage failures */ }
}

export function clearTabSession(): void {
  memoryTabUserId = null
  try {
    if (typeof window !== 'undefined' && window.sessionStorage) {
      window.sessionStorage.removeItem(TAB_SESSION_KEY)
      window.sessionStorage.removeItem(TAB_OAUTH_KEY)
    }
  } catch { /* ignore */ }
}

export function markOAuthPending(now = Date.now()): void {
  try {
    if (typeof window !== 'undefined' && window.sessionStorage) {
      window.sessionStorage.setItem(TAB_OAUTH_KEY, String(now))
    }
  } catch { /* ignore */ }
}

export function hasOAuthPending(now = Date.now()): boolean {
  try {
    if (typeof window === 'undefined' || !window.sessionStorage) return false
    const raw = window.sessionStorage.getItem(TAB_OAUTH_KEY)
    if (!raw) return false
    const startedAt = Number(raw)
    if (!Number.isFinite(startedAt) || now < startedAt || now - startedAt > OAUTH_PENDING_TTL_MS) {
      window.sessionStorage.removeItem(TAB_OAUTH_KEY)
      return false
    }
    return true
  } catch {
    return false
  }
}

export function clearOAuthPending(): void {
  try {
    if (typeof window !== 'undefined' && window.sessionStorage) {
      window.sessionStorage.removeItem(TAB_OAUTH_KEY)
    }
  } catch { /* ignore */ }
}

export function broadcastAuthEvent(kind: AuthSyncEvent): void {
  const payload = { kind, sender: TAB_INSTANCE_ID, at: Date.now() }
  try {
    if (typeof BroadcastChannel === 'function') {
      const channel = new BroadcastChannel(SYNC_CHANNEL_NAME)
      channel.postMessage(payload)
      channel.close()
    }
  } catch { /* ignore unsupported environments */ }
  try {
    if (typeof window !== 'undefined' && window.localStorage) {
      window.localStorage.setItem(SYNC_STORAGE_KEY, JSON.stringify(payload))
      window.localStorage.removeItem(SYNC_STORAGE_KEY)
    }
  } catch { /* ignore */ }
}

function parseSyncPayload(raw: unknown): AuthSyncEvent | null {
  if (!raw || typeof raw !== 'object') return null
  const record = raw as Record<string, unknown>
  if (record.sender === TAB_INSTANCE_ID) return null
  if (
    record.kind === 'logout'
    || record.kind === 'session-replaced'
    || record.kind === 'email-verified'
  ) {
    return record.kind
  }
  return null
}

export function subscribeAuthEvents(onEvent: (kind: AuthSyncEvent) => void): () => void {
  let channel: BroadcastChannel | null = null
  try {
    if (typeof BroadcastChannel === 'function') {
      channel = new BroadcastChannel(SYNC_CHANNEL_NAME)
      channel.onmessage = (event: MessageEvent<unknown>) => {
        const kind = parseSyncPayload(event.data)
        if (kind) onEvent(kind)
      }
    }
  } catch {
    channel = null
  }

  const onStorage = (event: StorageEvent) => {
    if (event.key !== SYNC_STORAGE_KEY || !event.newValue) return
    try {
      const kind = parseSyncPayload(JSON.parse(event.newValue) as unknown)
      if (kind) onEvent(kind)
    } catch { /* ignore malformed event */ }
  }

  if (typeof window !== 'undefined' && typeof window.addEventListener === 'function') {
    window.addEventListener('storage', onStorage)
  }

  return () => {
    try { channel?.close() } catch { /* ignore */ }
    if (typeof window !== 'undefined' && typeof window.removeEventListener === 'function') {
      window.removeEventListener('storage', onStorage)
    }
  }
}

export function isSafeOAuthAuthorizeUrl(rawUrl: string, provider: 'google' | 'github'): boolean {
  try {
    const parsed = new URL(rawUrl)
    if (parsed.protocol !== 'https:' || parsed.username || parsed.password) return false
    if (provider === 'github') {
      return parsed.hostname === 'github.com' && parsed.pathname === '/login/oauth/authorize'
    }
    return parsed.hostname === 'accounts.google.com' && parsed.pathname === '/o/oauth2/v2/auth'
  } catch {
    return false
  }
}
