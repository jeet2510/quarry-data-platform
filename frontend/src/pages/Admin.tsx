import { useCallback, useEffect, useState } from 'react'
import { Admin as AdminApi, errorMessage, Jobs } from '../api/client'
import type { AdminUser, Job } from '../api/types'
import DataExplorer from '../components/DataExplorer'
import StatusChip from '../components/StatusChip'
import { useAuth } from '../auth/AuthContext'

type Stats = Awaited<ReturnType<typeof AdminApi.stats>>

export default function AdminPage() {
  const { user: me } = useAuth()
  const [tab, setTab] = useState<'users' | 'jobs' | 'data'>('users')
  const [users, setUsers] = useState<AdminUser[]>([])
  const [jobs, setJobs] = useState<Job[]>([])
  const [stats, setStats] = useState<Stats | null>(null)
  const [error, setError] = useState('')

  const load = useCallback(async () => {
    try {
      const [u, s, j] = await Promise.all([AdminApi.users(), AdminApi.stats(), Jobs.list()])
      setUsers(u); setStats(s); setJobs(j)
    } catch (e) { setError(errorMessage(e)) }
  }, [])
  useEffect(() => { load() }, [load])

  const patch = async (id: string, body: { role?: 'user' | 'admin'; is_active?: boolean }) => {
    setError('')
    try { await AdminApi.updateUser(id, body); await load() } catch (e) { setError(errorMessage(e)) }
  }

  const tabBtn = (id: typeof tab, label: string) => (
    <button role="tab" aria-selected={tab === id} onClick={() => setTab(id)}
      className={`border-b-2 px-4 py-2 text-sm font-medium ${tab === id ? 'border-brand text-brand' : 'border-transparent text-ink-soft hover:text-ink'}`}>{label}</button>
  )

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold">Admin control center</h1>
        <p className="text-sm text-ink-soft">Every user, job and record in the system.</p>
      </header>

      {stats && (
        <dl className="grid grid-cols-2 gap-3 md:grid-cols-4">
          {[
            ['Users', `${stats.active_users} active of ${stats.users}`],
            ['Records', stats.records.toLocaleString()],
            ['Jobs running', String((stats.jobs.running ?? 0) + (stats.jobs.pending ?? 0))],
            ['Avg. quality', stats.avg_quality == null ? '—' : `${Math.round(stats.avg_quality * 100)}%`],
          ].map(([k, v]) => (
            <div key={k} className="panel p-4"><dt className="text-xs text-ink-soft">{k}</dt><dd className="mt-1 text-xl font-semibold">{v}</dd></div>
          ))}
        </dl>
      )}

      {error && <p role="alert" className="rounded bg-danger-soft p-2 text-sm text-danger">{error}</p>}

      <div role="tablist" className="flex border-b border-paper-line">
        {tabBtn('users', 'Users')}{tabBtn('jobs', 'All jobs')}{tabBtn('data', 'Global data explorer')}
      </div>

      {tab === 'users' && (
        <div className="panel overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-paper-line bg-paper/60"><tr>
              {['Email', 'Role', 'Status', 'Jobs run', 'Records', 'Avg. quality', 'Joined'].map((h) => <th key={h} className="px-3 py-2 font-semibold">{h}</th>)}
            </tr></thead>
            <tbody>
              {users.map((u) => {
                const self = u.id === me?.id
                return (
                  <tr key={u.id} className="border-b border-paper-line last:border-0">
                    <td className="px-3 py-2 font-medium">{u.email}{self && <span className="ml-2 text-xs text-ink-soft">(you)</span>}</td>
                    <td className="px-3 py-2">
                      <select aria-label={`Role for ${u.email}`} className="input !w-auto !py-1" disabled={self} value={u.role} onChange={(e) => patch(u.id, { role: e.target.value as 'user' | 'admin' })}>
                        <option value="user">User</option><option value="admin">Admin</option>
                      </select>
                    </td>
                    <td className="px-3 py-2">
                      <button disabled={self} onClick={() => patch(u.id, { is_active: !u.is_active })}
                        className={`rounded-full border px-2.5 py-0.5 text-xs font-medium disabled:opacity-50 ${u.is_active ? 'border-ok/30 bg-ok-soft text-ok' : 'border-danger/30 bg-danger-soft text-danger'}`}>
                        {u.is_active ? 'Active' : 'Deactivated'}
                      </button>
                    </td>
                    <td className="px-3 py-2">{u.total_jobs}</td>
                    <td className="px-3 py-2">{u.total_records.toLocaleString()}</td>
                    <td className="px-3 py-2">{u.avg_quality == null ? '—' : `${Math.round(u.avg_quality * 100)}%`}</td>
                    <td className="px-3 py-2 text-ink-soft">{new Date(u.created_at).toLocaleDateString()}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}

      {tab === 'jobs' && (
        <div className="panel overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-paper-line bg-paper/60"><tr>
              {['Job', 'Owner', 'Status', 'Records', 'Started'].map((h) => <th key={h} className="px-3 py-2 font-semibold">{h}</th>)}
            </tr></thead>
            <tbody>
              {jobs.map((j) => (
                <tr key={j.id} className="border-b border-paper-line last:border-0">
                  <td className="px-3 py-2 font-medium">{j.name || j.source}</td>
                  <td className="px-3 py-2">{j.owner_email}</td>
                  <td className="px-3 py-2"><StatusChip status={j.status} /></td>
                  <td className="px-3 py-2">{j.records_found.toLocaleString()}</td>
                  <td className="px-3 py-2 text-ink-soft">{new Date(j.created_at).toLocaleString()}</td>
                </tr>
              ))}
              {jobs.length === 0 && <tr><td colSpan={5} className="px-3 py-10 text-center text-ink-soft">No jobs have been run yet.</td></tr>}
            </tbody>
          </table>
        </div>
      )}

      {tab === 'data' && <DataExplorer admin jobs={jobs} />}
    </div>
  )
}
