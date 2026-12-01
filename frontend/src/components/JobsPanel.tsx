import { useState } from 'react'
import { Jobs, errorMessage } from '../api/client'
import type { Job } from '../api/types'
import StatusChip from './StatusChip'

const duration = (j: Job) => {
  if (!j.started_at) return ''
  const end = j.completed_at ? new Date(j.completed_at) : new Date()
  const s = Math.max(0, Math.round((end.getTime() - new Date(j.started_at).getTime()) / 1000))
  return s < 60 ? `${s}s` : `${Math.floor(s / 60)}m ${s % 60}s`
}

export default function JobsPanel({ jobs, onChanged, onSelect }: { jobs: Job[]; onChanged: () => void; onSelect: (id: string) => void }) {
  const [error, setError] = useState('')
  const remove = async (j: Job) => {
    if (!window.confirm('Delete this job and all records it collected?')) return
    try { await Jobs.remove(j.id); onChanged() } catch (e) { setError(errorMessage(e)) }
  }
  if (jobs.length === 0) {
    return <div className="panel p-6 text-sm text-ink-soft">No jobs yet. Create one from “New scrape job”.</div>
  }
  return (
    <div className="panel divide-y divide-paper-line">
      {error && <p role="alert" className="bg-danger-soft p-2 text-sm text-danger">{error}</p>}
      {jobs.slice(0, 8).map((j) => (
        <div key={j.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 p-3">
          <div className="min-w-[12rem] flex-1">
            <div className="flex items-center gap-2">
              <span className="font-medium">{j.name || j.source}</span><StatusChip status={j.status} />
            </div>
            <div className="text-xs text-ink-soft">
              {new Date(j.created_at).toLocaleString()} · {j.records_found.toLocaleString()} records {duration(j) && `· ${duration(j)}`}
            </div>
            {j.status === 'failed' && j.error_log && (
              <details className="mt-1 text-xs text-danger"><summary className="cursor-pointer">Why it failed</summary><pre className="mt-1 max-h-32 overflow-auto whitespace-pre-wrap">{j.error_log}</pre></details>
            )}
          </div>
          {(j.status === 'running' || j.status === 'pending') && (
            <div className="w-40" role="progressbar" aria-valuenow={j.progress} aria-valuemin={0} aria-valuemax={100} aria-label="Job progress">
              <div className="h-2 overflow-hidden rounded bg-paper-line"><div className="h-full bg-brand transition-all" style={{ width: `${Math.max(j.progress, j.status === 'running' ? 4 : 0)}%` }} /></div>
              <div className="mt-0.5 text-right text-xs text-ink-soft">{j.status === 'pending' ? 'Waiting for a worker' : `${j.progress}%`}</div>
            </div>
          )}
          <div className="flex gap-1">
            <button className="btn-ghost !px-2.5 !py-1" onClick={() => onSelect(j.id)}>View records</button>
            <button className="btn-danger !px-2.5 !py-1" onClick={() => remove(j)}>Delete</button>
          </div>
        </div>
      ))}
    </div>
  )
}
