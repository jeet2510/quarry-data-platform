import { FormEvent, useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import { errorMessage } from '../api/client'
import { homeFor, useAuth } from '../auth/AuthContext'

export default function Login() {
  const { user, login, register } = useAuth()
  const nav = useNavigate()
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  if (user) return <Navigate to={homeFor(user.role)} replace />

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true); setError('')
    try {
      const u = await (mode === 'login' ? login(email, password) : register(email, password))
      nav(homeFor(u.role), { replace: true })
    } catch (err) { setError(errorMessage(err)) } finally { setBusy(false) }
  }

  return (
    <div className="grid min-h-screen md:grid-cols-[1.1fr_1fr]">
      <div className="hidden flex-col justify-between bg-brand p-12 text-white md:flex">
        <div className="text-2xl font-bold tracking-tight">Datatrawl</div>
        <div>
          <p className="max-w-md text-3xl font-semibold leading-tight">Collect web data once. Analyse it anywhere.</p>
          <p className="mt-4 max-w-md text-white/80">
            Every record is deduplicated, scored for completeness and stored in a clean schema, ready for Pandas, scikit-learn and Parquet.
          </p>
        </div>
        <div className="text-sm text-white/60">Scrape · Clean · Export</div>
      </div>
      <div className="flex items-center justify-center p-6">
        <form onSubmit={submit} className="w-full max-w-sm">
          <h1 className="mb-1 text-2xl font-semibold">{mode === 'login' ? 'Sign in' : 'Create your account'}</h1>
          <p className="mb-6 text-sm text-ink-soft">{mode === 'login' ? 'Welcome back.' : 'New accounts are standard users.'}</p>
          <label className="label" htmlFor="email">Email</label>
          <input id="email" className="input mb-4" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
          <label className="label" htmlFor="password">Password</label>
          <input id="password" className="input" type="password" required minLength={mode === 'register' ? 8 : undefined} maxLength={72}
            autoComplete={mode === 'login' ? 'current-password' : 'new-password'} value={password} onChange={(e) => setPassword(e.target.value)} />
          {mode === 'register' && <p className="hint">At least 8 characters.</p>}
          {error && <p role="alert" className="mt-4 rounded bg-danger-soft p-2 text-sm text-danger">{error}</p>}
          <button className="btn-primary mt-6 w-full" disabled={busy}>{busy ? 'Please wait…' : mode === 'login' ? 'Sign in' : 'Create account'}</button>
          <button type="button" className="mt-4 w-full text-sm text-brand hover:underline" onClick={() => { setMode(mode === 'login' ? 'register' : 'login'); setError('') }}>
            {mode === 'login' ? 'Need an account? Register' : 'Already registered? Sign in'}
          </button>
        </form>
      </div>
    </div>
  )
}
