import type { JobStatus } from '../api/types'

const STYLES: Record<JobStatus, string> = {
  pending: 'bg-paper text-ink-soft border-paper-line',
  running: 'bg-brand-soft text-brand-dark border-brand/30',
  completed: 'bg-ok-soft text-ok border-ok/30',
  failed: 'bg-danger-soft text-danger border-danger/30',
}
const LABEL: Record<JobStatus, string> = { pending: 'Queued', running: 'Running', completed: 'Completed', failed: 'Failed' }

export default function StatusChip({ status }: { status: JobStatus }) {
  return <span className={`inline-block rounded-full border px-2 py-0.5 text-xs font-medium ${STYLES[status]}`}>{LABEL[status]}</span>
}
