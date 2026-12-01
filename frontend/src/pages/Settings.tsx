import { FormEvent, useEffect, useState } from 'react'
import { errorMessage, KeyStatus, Settings } from '../api/client'

export default function SettingsPage() {
    const [status, setStatus] = useState<KeyStatus | null>(null)
    const [key, setKey] = useState('')
    const [msg, setMsg] = useState<{ kind: 'ok' | 'error'; text: string } | null>(null)
    const [busy, setBusy] = useState(false)

    useEffect(() => { Settings.keys().then(setStatus).catch((e) => setMsg({ kind: 'error', text: errorMessage(e) })) }, [])

    const save = async (e: FormEvent) => {
        e.preventDefault()
        setBusy(true); setMsg(null)
        try { setStatus(await Settings.setGoogleMaps(key)); setKey(''); setMsg({ kind: 'ok', text: 'Key saved.' }) }
        catch (err) { setMsg({ kind: 'error', text: errorMessage(err) }) } finally { setBusy(false) }
    }
    const remove = async () => {
        if (!window.confirm('Remove your saved Google Maps key?')) return
        try { setStatus(await Settings.removeGoogleMaps()); setMsg({ kind: 'ok', text: 'Key removed.' }) }
        catch (err) { setMsg({ kind: 'error', text: errorMessage(err) }) }
    }
    const gm = status?.google_maps

    return (
        <div className="max-w-2xl space-y-6">
            <header>
                <h1 className="text-2xl font-semibold">Settings</h1>
                <p className="text-sm text-ink-soft">Keys you add here are used only for your own scrape jobs.</p>
            </header>

            <section className="panel space-y-4 p-5">
                <div className="flex items-center justify-between">
                    <h2 className="font-semibold">Google Maps (Places API) key</h2>
                    {gm && (
                        <span className={`rounded-full border px-2 py-0.5 text-xs font-medium ${gm.configured ? 'border-ok/30 bg-ok-soft text-ok' : 'border-paper-line bg-paper text-ink-soft'}`}>
                            {gm.configured ? `Saved · ends in ${gm.last4}` : 'Not set'}
                        </span>
                    )}
                </div>
                <p className="text-sm text-ink-soft">
                    Create a key in Google Cloud Console, enable <em>Places API (New)</em> and billing, and restrict the key to that API.
                    Usage is billed to your Google account. For safety, we never show the saved key again; paste a new one to replace it.
                </p>
                <form onSubmit={save} className="flex flex-wrap items-end gap-2">
                    <div className="min-w-[16rem] flex-1">
                        <label className="label" htmlFor="gm-key">{gm?.configured ? 'Replace key' : 'API key'}</label>
                        <input id="gm-key" className="input" type="password" autoComplete="off" spellCheck={false}
                            value={key} onChange={(e) => setKey(e.target.value)} placeholder="AIza…" />
                    </div>
                    <button className="btn-primary" disabled={busy || key.trim().length < 20}>{busy ? 'Saving…' : 'Save key'}</button>
                    {gm?.configured && <button type="button" className="btn-danger" onClick={remove}>Remove</button>}
                </form>
                {msg && <p role={msg.kind === 'error' ? 'alert' : 'status'} className={`rounded p-2 text-sm ${msg.kind === 'error' ? 'bg-danger-soft text-danger' : 'bg-ok-soft text-ok'}`}>{msg.text}</p>}
            </section>
        </div>
    )
}