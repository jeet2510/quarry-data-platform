import {
  ColumnDef, flexRender, getCoreRowModel, SortingState, useReactTable,
} from '@tanstack/react-table'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { Admin, Data, errorMessage } from '../api/client'
import type { AdminUser, DataFilters, Entity, Facets, Job } from '../api/types'
import EditModal from './EditModal'
import ExportMenu from './ExportMenu'
import ImportModal from './ImportModal'
import QualityMeter from './QualityMeter'

interface Props {
  admin?: boolean
  jobs?: Job[]
  refreshKey?: number
  presetJobId?: string
}

const PAGE_SIZES = [25, 50, 100]
const fmtDate = (s: string) => new Date(s).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })

export default function DataExplorer({ admin = false, jobs = [], refreshKey = 0, presetJobId }: Props) {
  const [filters, setFilters] = useState<DataFilters>({ job_id: presetJobId })
  const [qInput, setQInput] = useState('')
  const [sorting, setSorting] = useState<SortingState>([{ id: 'scraped_at', desc: true }])
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(25)
  const [rows, setRows] = useState<Entity[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [selection, setSelection] = useState<Record<string, boolean>>({})
  const [facets, setFacets] = useState<Facets>({ categories: [], countries: [], cities: [] })
  const [users, setUsers] = useState<AdminUser[]>([])
  const [editing, setEditing] = useState<Entity | null>(null)
  const [importing, setImporting] = useState(false)
  const [msg, setMsg] = useState<{ kind: 'ok' | 'error'; text: string } | null>(null)
  const [tick, setTick] = useState(0)
  const reload = useCallback(() => setTick((t) => t + 1), [])

  const sortBy = sorting[0]?.id ?? 'scraped_at'
  const sortDir: 'asc' | 'desc' = sorting[0]?.desc === false ? 'asc' : 'desc'

  useEffect(() => { setFilters((f) => ({ ...f, job_id: presetJobId })); setPage(1); setSelection({}) }, [presetJobId])

  // debounce the free-text search
  useEffect(() => {
    const t = setTimeout(() => { setFilters((f) => ({ ...f, q: qInput || undefined })); setPage(1) }, 300)
    return () => clearTimeout(t)
  }, [qInput])

  useEffect(() => { if (admin) Admin.users().then(setUsers).catch(() => undefined) }, [admin])
  useEffect(() => { Data.facets({ user_id: filters.user_id }).then(setFacets).catch(() => undefined) }, [filters.user_id, tick, refreshKey])

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    Data.list(filters, page, pageSize, sortBy, sortDir)
      .then((r) => { if (!cancelled) { setRows(r.items); setTotal(r.total) } })
      .catch((e) => !cancelled && setMsg({ kind: 'error', text: errorMessage(e) }))
      .finally(() => !cancelled && setLoading(false))
    return () => { cancelled = true }
  }, [filters, page, pageSize, sortBy, sortDir, tick, refreshKey])

  const setFilter = (patch: Partial<DataFilters>) => { setFilters((f) => ({ ...f, ...patch })); setPage(1); setSelection({}) }
  const selectedIds = Object.keys(selection).filter((k) => selection[k])
  const pageCount = Math.max(1, Math.ceil(total / pageSize))

  const columns = useMemo<ColumnDef<Entity>[]>(() => {
    const cols: ColumnDef<Entity>[] = [
      {
        id: 'select', enableSorting: false,
        header: ({ table }) => (
          <input type="checkbox" aria-label="Select all on this page" checked={table.getIsAllRowsSelected()} onChange={table.getToggleAllRowsSelectedHandler()} />
        ),
        cell: ({ row }) => <input type="checkbox" aria-label={`Select ${row.original.title}`} checked={row.getIsSelected()} onChange={row.getToggleSelectedHandler()} />,
      },
      {
        accessorKey: 'title', header: 'Title',
        cell: ({ row }) => (
          <div className="max-w-xs">
            {row.original.source_url
              ? <a href={row.original.source_url} target="_blank" rel="noreferrer" className="font-medium text-brand hover:underline">{row.original.title}</a>
              : <span className="font-medium">{row.original.title}</span>}
            {row.original.is_imported && <span className="ml-2 rounded bg-paper px-1.5 py-0.5 text-[11px] text-ink-soft">imported</span>}
          </div>
        ),
      },
      { accessorKey: 'category', header: 'Category', cell: ({ getValue }) => (getValue<string | null>() ?? '—') },
      {
        id: 'city', header: 'Location',
        accessorFn: (r) => [r.city, r.state, r.country].filter(Boolean).join(', ') || '—',
      },
      { accessorKey: 'rating', header: 'Rating', cell: ({ getValue }) => (getValue<number | null>() ?? '—') },
      {
        accessorKey: 'price_numeric', header: 'Price',
        cell: ({ row }) => row.original.price_numeric == null ? '—' : `${row.original.currency ?? ''} ${row.original.price_numeric.toFixed(2)}`.trim(),
      },
      { accessorKey: 'data_quality_score', header: 'Quality', cell: ({ getValue }) => <QualityMeter score={getValue<number>()} /> },
      { accessorKey: 'scraped_at', header: 'Scraped', cell: ({ getValue }) => <span className="whitespace-nowrap text-ink-soft">{fmtDate(getValue<string>())}</span> },
    ]
    if (admin) cols.splice(2, 0, { id: 'owner', header: 'Owner', enableSorting: false, accessorFn: (r) => r.owner_email ?? '—' })
    cols.push({
      id: 'actions', header: '', enableSorting: false,
      cell: ({ row }) => (
        <div className="flex gap-1">
          <button className="rounded px-2 py-1 text-xs text-brand hover:bg-brand-soft" onClick={() => setEditing(row.original)}>Edit</button>
          <button className="rounded px-2 py-1 text-xs text-danger hover:bg-danger-soft" onClick={() => removeOne(row.original)}>Delete</button>
        </div>
      ),
    })
    return cols
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [admin])

  const removeOne = async (e: Entity) => {
    if (!window.confirm(`Delete “${e.title}”?`)) return
    try { await Data.remove(e.id); setMsg({ kind: 'ok', text: 'Record deleted.' }); reload() }
    catch (err) { setMsg({ kind: 'error', text: errorMessage(err) }) }
  }
  const removeSelected = async () => {
    if (!window.confirm(`Delete ${selectedIds.length} selected records? This cannot be undone.`)) return
    try {
      const r = await Data.bulkDelete(selectedIds)
      setSelection({}); setMsg({ kind: 'ok', text: `Deleted ${r.deleted} records.` }); reload()
    } catch (err) { setMsg({ kind: 'error', text: errorMessage(err) }) }
  }

  const table = useReactTable({
    data: rows, columns, getRowId: (r) => r.id, getCoreRowModel: getCoreRowModel(),
    manualPagination: true, manualSorting: true, pageCount,
    state: { sorting, rowSelection: selection, pagination: { pageIndex: page - 1, pageSize } },
    enableRowSelection: true, enableSortingRemoval: false,
    onSortingChange: (u) => { setSorting(u); setPage(1) },
    onRowSelectionChange: setSelection,
  })

  return (
    <section aria-label="Scraped data">
      <div className="mb-3 flex flex-wrap items-end gap-3">
        <div className="min-w-[14rem] flex-1">
          <label className="label" htmlFor="q">Search</label>
          <input id="q" className="input" placeholder="Title, category, city, website, email" value={qInput} onChange={(e) => setQInput(e.target.value)} />
        </div>
        {admin && (
          <div>
            <label className="label" htmlFor="f-user">User</label>
            <select id="f-user" className="input" value={filters.user_id ?? ''} onChange={(e) => setFilter({ user_id: e.target.value || undefined })}>
              <option value="">All users</option>
              {users.map((u) => <option key={u.id} value={u.id}>{u.email}</option>)}
            </select>
          </div>
        )}
        <div>
          <label className="label" htmlFor="f-job">Job</label>
          <select id="f-job" className="input" value={filters.job_id ?? ''} onChange={(e) => setFilter({ job_id: e.target.value || undefined })}>
            <option value="">All jobs</option>
            {jobs.map((j) => <option key={j.id} value={j.id}>{(j.name || j.source)} · {new Date(j.created_at).toLocaleDateString()}</option>)}
          </select>
        </div>
        <div>
          <label className="label" htmlFor="f-cat">Category</label>
          <select id="f-cat" className="input" value={filters.category ?? ''} onChange={(e) => setFilter({ category: e.target.value || undefined })}>
            <option value="">Any</option>
            {facets.categories.map((c) => <option key={c}>{c}</option>)}
          </select>
        </div>
        <div>
          <label className="label" htmlFor="f-country">Country</label>
          <select id="f-country" className="input" value={filters.country ?? ''} onChange={(e) => setFilter({ country: e.target.value || undefined })}>
            <option value="">Any</option>
            {facets.countries.map((c) => <option key={c}>{c}</option>)}
          </select>
        </div>
        <div>
          <label className="label" htmlFor="f-q">Min quality</label>
          <select id="f-q" className="input" value={filters.min_quality ?? ''} onChange={(e) => setFilter({ min_quality: e.target.value ? Number(e.target.value) : undefined })}>
            <option value="">Any</option><option value="0.4">40%+</option><option value="0.6">60%+</option><option value="0.8">80%+</option>
          </select>
        </div>
        <div>
          <label className="label" htmlFor="f-from">From</label>
          <input id="f-from" type="date" className="input" value={filters.date_from ?? ''} onChange={(e) => setFilter({ date_from: e.target.value || undefined })} />
        </div>
        <div>
          <label className="label" htmlFor="f-to">To</label>
          <input id="f-to" type="date" className="input" value={filters.date_to ?? ''} onChange={(e) => setFilter({ date_to: e.target.value || undefined })} />
        </div>
      </div>

      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-ink-soft" aria-live="polite">
          {loading ? 'Loading…' : `${total.toLocaleString()} record${total === 1 ? '' : 's'}`}
          {selectedIds.length > 0 && ` · ${selectedIds.length} selected`}
        </p>
        <div className="flex gap-2">
          {selectedIds.length > 0 && <button className="btn-danger" onClick={removeSelected}>Delete selected</button>}
          {!admin && <button className="btn-ghost" onClick={() => setImporting(true)}>Import</button>}
          <ExportMenu filters={filters} sortBy={sortBy} sortDir={sortDir} onMessage={setMsg} />
        </div>
      </div>

      {msg && (
        <p role={msg.kind === 'error' ? 'alert' : 'status'} className={`mb-3 rounded p-2 text-sm ${msg.kind === 'error' ? 'bg-danger-soft text-danger' : 'bg-ok-soft text-ok'}`}>
          {msg.text} <button className="ml-2 underline" onClick={() => setMsg(null)}>Dismiss</button>
        </p>
      )}

      <div className="panel overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-paper-line bg-paper/60">
            {table.getHeaderGroups().map((hg) => (
              <tr key={hg.id}>
                {hg.headers.map((h) => {
                  const sorted = h.column.getIsSorted()
                  return (
                    <th key={h.id} className="px-3 py-2 font-semibold" aria-sort={sorted === 'asc' ? 'ascending' : sorted === 'desc' ? 'descending' : undefined}>
                      {h.column.getCanSort() ? (
                        <button className="inline-flex items-center gap-1 hover:text-brand" onClick={h.column.getToggleSortingHandler()}>
                          {flexRender(h.column.columnDef.header, h.getContext())}
                          <span aria-hidden className="text-xs text-ink-faint">{sorted === 'asc' ? '▲' : sorted === 'desc' ? '▼' : '↕'}</span>
                        </button>
                      ) : flexRender(h.column.columnDef.header, h.getContext())}
                    </th>
                  )
                })}
              </tr>
            ))}
          </thead>
          <tbody>
            {table.getRowModel().rows.map((r) => (
              <tr key={r.id} className="border-b border-paper-line last:border-0 hover:bg-paper/50">
                {r.getVisibleCells().map((c) => <td key={c.id} className="px-3 py-2 align-top">{flexRender(c.column.columnDef.cell, c.getContext())}</td>)}
              </tr>
            ))}
            {!loading && rows.length === 0 && (
              <tr><td colSpan={columns.length} className="px-3 py-12 text-center text-ink-soft">
                No records match. {admin ? 'Adjust the filters above.' : 'Start a scrape job, import a file, or loosen the filters.'}
              </td></tr>
            )}
          </tbody>
        </table>
      </div>

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-sm">
        <label className="flex items-center gap-2">Rows per page
          <select className="input !w-auto" value={pageSize} onChange={(e) => { setPageSize(Number(e.target.value)); setPage(1) }}>
            {PAGE_SIZES.map((s) => <option key={s}>{s}</option>)}
          </select>
        </label>
        <div className="flex items-center gap-2">
          <button className="btn-ghost" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button>
          <span>Page {page} of {pageCount}</span>
          <button className="btn-ghost" disabled={page >= pageCount} onClick={() => setPage(page + 1)}>Next</button>
        </div>
      </div>

      {editing && <EditModal entity={editing} onClose={() => setEditing(null)} onSaved={() => { setMsg({ kind: 'ok', text: 'Record updated.' }); reload() }} />}
      {importing && <ImportModal onClose={() => setImporting(false)} onImported={reload} />}
    </section>
  )
}
