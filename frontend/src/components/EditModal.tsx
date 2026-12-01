import { useState } from 'react'
import { Data, errorMessage } from '../api/client'
import type { Entity, EntityEdit } from '../api/types'
import Modal from './Modal'

const FIELDS: { key: keyof EntityEdit; label: string; type?: 'number' }[] = [
  { key: 'title', label: 'Title' }, { key: 'category', label: 'Category' }, { key: 'sub_category', label: 'Sub-category' },
  { key: 'country', label: 'Country' }, { key: 'state', label: 'State / region' }, { key: 'city', label: 'City' },
  { key: 'postal_code', label: 'Postal code' }, { key: 'rating', label: 'Rating', type: 'number' },
  { key: 'price_numeric', label: 'Price', type: 'number' }, { key: 'currency', label: 'Currency' },
  { key: 'contact_email', label: 'Email' }, { key: 'contact_phone', label: 'Phone' }, { key: 'website_url', label: 'Website' },
]

export default function EditModal({ entity, onClose, onSaved }: { entity: Entity; onClose: () => void; onSaved: () => void }) {
  const [form, setForm] = useState<Record<string, string>>(
    Object.fromEntries(FIELDS.map((f) => [f.key, entity[f.key as keyof Entity] == null ? '' : String(entity[f.key as keyof Entity])])),
  )
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const save = async () => {
    const body: Record<string, unknown> = {}
    for (const f of FIELDS) {
      const original = entity[f.key as keyof Entity] == null ? '' : String(entity[f.key as keyof Entity])
      if (form[f.key] === original) continue
      body[f.key] = form[f.key] === '' ? null : f.type === 'number' ? Number(form[f.key]) : form[f.key]
    }
    if (Object.keys(body).length === 0) return onClose()
    setBusy(true); setError('')
    try { await Data.update(entity.id, body as EntityEdit); onSaved(); onClose() }
    catch (e) { setError(errorMessage(e)) } finally { setBusy(false) }
  }

  return (
    <Modal title="Edit record" onClose={onClose} wide>
      <div className="grid gap-3 sm:grid-cols-2">
        {FIELDS.map((f) => (
          <div key={f.key} className={f.key === 'title' || f.key === 'website_url' ? 'sm:col-span-2' : ''}>
            <label className="label" htmlFor={`e-${f.key}`}>{f.label}</label>
            <input id={`e-${f.key}`} className="input" type={f.type ?? 'text'} step={f.type ? 'any' : undefined}
              value={form[f.key]} onChange={(e) => setForm({ ...form, [f.key]: e.target.value })} />
          </div>
        ))}
      </div>
      {error && <p role="alert" className="mt-3 rounded bg-danger-soft p-2 text-sm text-danger">{error}</p>}
      <div className="mt-5 flex justify-end gap-2">
        <button className="btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn-primary" disabled={busy} onClick={save}>{busy ? 'Saving…' : 'Save changes'}</button>
      </div>
    </Modal>
  )
}
