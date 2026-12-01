import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { Jobs } from '../api/client'
import type { Job } from '../api/types'
import DataExplorer from '../components/DataExplorer'
import JobsPanel from '../components/JobsPanel'

export default function Explorer() {
  const [jobs, setJobs] = useState<Job[]>([])
  const [refreshKey, setRefreshKey] = useState(0)
  const [jobFilter, setJobFilter] = useState<string | undefined>()
  const activeBefore = useRef(0)

  const load = useCallback(async () => {
    try {
      const next = await Jobs.list()
      const active = next.filter((j) => j.status === 'pending' || j.status === 'running').length
      // a job just finished (or new rows arrived while running): refresh the table
      if (active < activeBefore.current || active > 0) setRefreshKey((k) => k + 1)
      activeBefore.current = active
      setJobs(next)
    } catch { /* surfaced by the table's own request */ }
  }, [])

  useEffect(() => { load() }, [load])
  const hasActive = jobs.some((j) => j.status === 'pending' || j.status === 'running')
  useEffect(() => {
    if (!hasActive) return
    const t = setInterval(load, 3000)  // poll only while something is running
    return () => clearInterval(t)
  }, [hasActive, load])

  return (
    <div className="space-y-8">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">My data and jobs</h1>
          <p className="text-sm text-ink-soft">Only records and jobs you created are shown here.</p>
        </div>
        <Link to="/jobs/new" className="btn-primary">New scrape job</Link>
      </header>
      <section aria-label="Recent jobs">
        <h2 className="mb-2 font-semibold">Recent jobs</h2>
        <JobsPanel jobs={jobs} onChanged={() => { load(); setRefreshKey((k) => k + 1) }} onSelect={setJobFilter} />
      </section>
      <section>
        <h2 className="mb-2 font-semibold">Records</h2>
        <DataExplorer jobs={jobs} refreshKey={refreshKey} presetJobId={jobFilter} />
      </section>
    </div>
  )
}
