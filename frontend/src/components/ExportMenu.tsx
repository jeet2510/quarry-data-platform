import { useState } from 'react'
import { Data, errorMessage } from '../api/client'
import type { DataFilters, ExportFormat } from '../api/types'

const FORMATS: { id: ExportFormat; label: string; note: string }[] = [
  { id: 'csv', label: 'CSV', note: 'Spreadsheets, quick looks' },
  { id: 'json', label: 'JSON', note: 'Keeps raw attributes nested' },
  { id: 'xlsx', label: 'Excel (.xlsx)', note: 'Excel and Sheets' },
  { id: 'parquet', label: 'Parquet', note: 'Pandas, Spark, ML pipelines' },
]

export default function ExportMenu({ filters, sortBy, sortDir, onMessage }: {
  filters: DataFilters; sortBy: string; sortDir: 'asc' | 'desc'; onMessage: (m: { kind: 'ok' | 'error'; text: string }) => void
}) {
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState<ExportFormat | null>(null)

  const run = async (f: ExportFormat) => {
    setBusy(f)
    try {
      const n = await Data.export(f, filters, sortBy, sortDir)
      onMessage({ kind: 'ok', text: `Exported ${n.toLocaleString()} rows as ${f.toUpperCase()}.` })
      setOpen(false)
    } catch (e) { onMessage({ kind: 'error', text: errorMessage(e) }) } finally { setBusy(null) }
  }

  return (
    <div className="relative">
      <button className="btn-ghost" aria-expanded={open} onClick={() => setOpen(!open)}>Export ▾</button>
      {open && (
        <div className="panel absolute right-0 z-20 mt-1 w-64 p-1 shadow-lg">
          <p className="px-3 py-2 text-xs text-ink-soft">Exports every row matching the current filters, not just this page.</p>
          {FORMATS.map((f) => (
            <button key={f.id} disabled={busy !== null} onClick={() => run(f.id)}
              className="block w-full rounded px-3 py-2 text-left hover:bg-brand-soft disabled:opacity-50">
              <span className="text-sm font-medium">{busy === f.id ? 'Preparing…' : f.label}</span>
              <span className="block text-xs text-ink-soft">{f.note}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  )
}
