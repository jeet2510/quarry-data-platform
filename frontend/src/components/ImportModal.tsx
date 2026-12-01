import { useState } from 'react'
import { Data, errorMessage } from '../api/client'
import type { ImportReport } from '../api/types'
import Modal from './Modal'

export default function ImportModal({ onClose, onImported }: { onClose: () => void; onImported: () => void }) {
  const [file, setFile] = useState<File | null>(null)
  const [mapping, setMapping] = useState('')
  const [report, setReport] = useState<ImportReport | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const run = async (dryRun: boolean) => {
    if (!file) return
    setBusy(true); setError('')
    try {
      const r = await Data.import(file, dryRun, mapping)
      setReport(r)
      if (!dryRun) onImported()
    } catch (e) { setError(errorMessage(e)) } finally { setBusy(false) }
  }

  return (
    <Modal title="Import data" onClose={onClose} wide>
      <p className="mb-3 text-sm text-ink-soft">
        Upload a CSV or JSON file. Column names such as <em>name</em>, <em>zip</em>, <em>lat</em> or <em>url</em> are matched
        automatically; anything unrecognised is kept as raw attributes. Rows already in your data are skipped.
      </p>
      <label className="label" htmlFor="imp-file">File</label>
      <input id="imp-file" type="file" accept=".csv,.json" className="input" onChange={(e) => { setFile(e.target.files?.[0] ?? null); setReport(null) }} />

      <details className="mt-3">
        <summary className="cursor-pointer text-sm font-medium">Custom column mapping (optional)</summary>
        <textarea className="input mt-2 h-20 font-sans" placeholder='{"Business Name": "title", "Region": "state"}' value={mapping} onChange={(e) => setMapping(e.target.value)} />
        <p className="hint">JSON object of file column to field name. Use "" to keep a column as a raw attribute.</p>
      </details>

      {error && <p role="alert" className="mt-3 rounded bg-danger-soft p-2 text-sm text-danger">{error}</p>}

      {report && (
        <div className="mt-4 rounded-md border border-paper-line p-3 text-sm">
          <p className="mb-2 font-medium">{report.dry_run ? 'Validation result (nothing saved)' : 'Import finished'}</p>
          <div className="grid grid-cols-4 gap-2 text-center">
            {[['Rows', report.total_rows], [report.dry_run ? 'Would insert' : 'Inserted', report.inserted], ['Skipped', report.skipped], ['Errors', report.errors]].map(([k, v]) => (
              <div key={k as string} className="rounded bg-paper p-2"><div className="text-lg font-semibold">{(v as number).toLocaleString()}</div><div className="text-xs text-ink-soft">{k}</div></div>
            ))}
          </div>
          {report.unmapped_columns.length > 0 && <p className="hint">Kept as raw attributes: {report.unmapped_columns.join(', ')}</p>}
          {report.error_rows.length > 0 && (
            <ul className="mt-2 max-h-32 overflow-auto text-xs text-danger">
              {report.error_rows.map((r) => <li key={r.row}>Row {r.row}: {r.errors.join('; ')}</li>)}
            </ul>
          )}
        </div>
      )}

      <div className="mt-5 flex justify-end gap-2">
        <button className="btn-ghost" onClick={onClose}>Close</button>
        <button className="btn-ghost" disabled={!file || busy} onClick={() => run(true)}>Validate only</button>
        <button className="btn-primary" disabled={!file || busy} onClick={() => run(false)}>{busy ? 'Working…' : 'Import'}</button>
      </div>
    </Modal>
  )
}
