import { createContext, ReactNode, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { Navigate, useLocation } from 'react-router-dom'
import { Auth, AuthResult, tokenStore } from '../api/client'
import type { Role, User } from '../api/types'

interface Ctx {
  user: User | null
  loading: boolean
  login: (email: string, password: string) => Promise<User>
  register: (email: string, password: string) => Promise<User>
  logout: () => void
}
const AuthCtx = createContext<Ctx | null>(null)

export const homeFor = (role: Role) => (role === 'admin' ? '/admin' : '/data')

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(!!tokenStore.get())

  useEffect(() => {
    if (!tokenStore.get()) return
    Auth.me().then(setUser).catch(() => tokenStore.clear()).finally(() => setLoading(false))
  }, [])

  const finish = useCallback((r: AuthResult) => { tokenStore.set(r.access_token); setUser(r.user); return r.user }, [])
  const value = useMemo<Ctx>(() => ({
    user, loading,
    login: async (e, p) => finish(await Auth.login(e, p)),
    register: async (e, p) => finish(await Auth.register(e, p)),
    logout: () => { tokenStore.clear(); setUser(null) },
  }), [user, loading, finish])

  return <AuthCtx.Provider value={value}>{children}</AuthCtx.Provider>
}

export function useAuth() {
  const ctx = useContext(AuthCtx)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}

export function RequireAuth({ children, role }: { children: ReactNode; role?: Role }) {
  const { user, loading } = useAuth()
  const loc = useLocation()
  if (loading) return <div className="p-10 text-ink-soft">Loading…</div>
  if (!user) return <Navigate to="/login" state={{ from: loc.pathname }} replace />
  if (role && user.role !== role) return <Navigate to={homeFor(user.role)} replace />
  return <>{children}</>
}
