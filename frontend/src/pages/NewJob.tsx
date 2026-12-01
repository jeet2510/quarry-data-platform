import { FormEvent, ReactNode, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { errorMessage, Jobs, Settings } from '../api/client'
import type { JobPayload, Source } from '../api/types'

const list = (s: string) => s.split(',').map((x) => x.trim()).filter(Boolean)
const num = (s: string) => (s.trim() === '' ? undefined : Number(s))

function Field({ label, id, hint, children }: { label: string; id: string; hint?: string; children: ReactNode }) {
  return <div><label className="label" htmlFor={id}>{label}</label>{children}{hint && <p className="hint">{hint}</p>}</div>
}

const CATEGORY_HINT: Record<string, string> = {
  books_toscrape: 'e.g. Travel, Mystery, Poetry',
  google_places: 'e.g. dentist, coffee shop, gym',
}

export default function NewJob() {
  const nav = useNavigate()
  const [sources, setSources] = useState<Source[]>([])
  const [hasMapsKey, setHasMapsKey] = useState<boolean | null>(null)
  const [f, setF] = useState({
    name: '', source: 'books_toscrape',
    country: '', state: '', city: '', postal_code: '', radius_km: '',
    category: '', sub_category: '', keywords: '', exclude_keywords: '',
    max_results: '100', max_pages: '5', depth: '1', delay: '1', date_posted: 'any',
    min_rating: '', min_price: '', max_price: '', render_js: false,
    start_url: '', selectors: '', filters: '',
  })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k: keyof typeof f, v: string | boolean) => setF((p) => ({ ...p, [k]: v }))

  useEffect(() => { Jobs.sources().then(setSources).catch((e) => setError(errorMessage(e))) }, [])
  useEffect(() => {
    Settings.keys().then((k) => setHasMapsKey(k.google_maps.configured)).catch(() => setHasMapsKey(null))
  }, [])

  const source = sources.find((s) => s.id === f.source)
  const isMaps = f.source === 'google_places'
  const missingKey = isMaps && hasMapsKey === false

  const parseJson = (label: string, raw: string): Record<string, never> | undefined => {
    if (!raw.trim()) return undefined
    try {
      const v = JSON.parse(raw)
      if (typeof v !== 'object' || Array.isArray(v) || v === null) throw new Error()
      return v
    } catch { throw new Error(`${label} must be a valid JSON object.`) }
  }

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    if (missingKey) return setError('Add your Google Maps API key in Settings before using this source.')
    let payload: JobPayload
    try {
      payload = {
        name: f.name || undefined, source: f.source,
        location: {
          country: f.country || undefined, state: f.state || undefined, city: f.city || undefined,
          postal_code: f.postal_code || undefined, radius_km: num(f.radius_km),
        },
        category: {
          category: f.category || undefined, sub_category: f.sub_category || undefined,
          keywords: list(f.keywords), exclude_keywords: list(f.exclude_keywords),
        },
        extra: {
          max_results: Number(f.max_results), max_pages: Number(f.max_pages), depth: Number(f.depth),
          request_delay_seconds: Number(f.delay), render_js: f.render_js, date_posted: f.date_posted,
          min_rating: num(f.min_rating), min_price: num(f.min_price), max_price: num(f.max_price),
          start_url: f.start_url || undefined,
          selectors: parseJson('Selectors', f.selectors),
          filters: parseJson('Custom filters', f.filters) ?? {},
        },
      }
    } catch (err) { return setError((err as Error).message) }
    setBusy(true)
    try { await Jobs.create(payload); nav('/data') } catch (err) { setError(errorMessage(err)) } finally { setBusy(false) }
  }

  return (
    <form onSubmit={submit} className="max-w-3xl space-y-6">
      <header>
        <h1 className="text-2xl font-semibold">New scrape job</h1>
        <p className="text-sm text-ink-soft">Tell the scraper where to look and what to keep. Results appear in My data and jobs as they arrive.</p>
      </header>

      <section className="panel space-y-4 p-5">
        <h2 className="font-semibold">Source</h2>
        <Field label="Job name (optional)" id="name">
          <input id="name" className="input" value={f.name} onChange={(e) => set('name', e.target.value)} maxLength={200} />
        </Field>
        <Field label="Scraping source" id="source" hint={source?.description}>
          <select id="source" className="input" value={f.source} onChange={(e) => set('source', e.target.value)}>
            {sources.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
          </select>
        </Field>
        {missingKey && (
          <p role="alert" className="rounded bg-amber-soft p-3 text-sm text-ink">
            This source needs your own Google Maps API key.{' '}
            <Link to="/settings" className="font-medium text-brand underline">Add it in Settings</Link> first.
          </p>
        )}
      </section>

      <section className="panel space-y-4 p-5">
        <h2 className="font-semibold">Location</h2>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Country" id="country"><input id="country" className="input" value={f.country} onChange={(e) => set('country', e.target.value)} /></Field>
          <Field label="State / region" id="state"><input id="state" className="input" value={f.state} onChange={(e) => set('state', e.target.value)} /></Field>
          <Field label="City" id="city"><input id="city" className="input" value={f.city} onChange={(e) => set('city', e.target.value)} /></Field>
          <Field label="Postal / ZIP code" id="zip"><input id="zip" className="input" value={f.postal_code} onChange={(e) => set('postal_code', e.target.value)} /></Field>
          <Field
            label="Radius (km)" id="radius"
            hint={isMaps ? 'Google Maps: also add {"latitude": …, "longitude": …} under Custom filters to search around that point (max 50 km).' : 'Stored with the job; used by sources that support geo search.'}
          >
            <input id="radius" type="number" min={0} className="input" value={f.radius_km} onChange={(e) => set('radius_km', e.target.value)} />
          </Field>
        </div>
        <p className="hint">
          {isMaps ? 'Location becomes part of the Google Maps search (for example “dentist in Nagpur, Maharashtra, India”).'
            : 'Location values fill in any record where the source doesn’t provide its own.'}
        </p>
      </section>

      <section className="panel space-y-4 p-5">
        <h2 className="font-semibold">Category and keywords</h2>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Primary category" id="cat" hint={CATEGORY_HINT[f.source]}>
            <input id="cat" className="input" value={f.category} onChange={(e) => set('category', e.target.value)} />
          </Field>
          <Field label="Sub-category" id="sub"><input id="sub" className="input" value={f.sub_category} onChange={(e) => set('sub_category', e.target.value)} /></Field>
          <Field label="Keywords" id="kw" hint={isMaps ? 'Comma separated. Each keyword runs its own Google Maps search.' : 'Comma separated. A record must contain at least one.'}>
            <input id="kw" className="input" value={f.keywords} onChange={(e) => set('keywords', e.target.value)} />
          </Field>
          <Field label="Exclude keywords" id="xkw" hint="Comma separated. Records containing any are dropped.">
            <input id="xkw" className="input" value={f.exclude_keywords} onChange={(e) => set('exclude_keywords', e.target.value)} />
          </Field>
        </div>
      </section>

      <details className="panel p-5">
        <summary className="cursor-pointer font-semibold">Advanced scraping factors</summary>
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <Field label="Max results" id="mr"><input id="mr" type="number" min={1} max={5000} className="input" value={f.max_results} onChange={(e) => set('max_results', e.target.value)} /></Field>
          <Field label="Max pages" id="mp" hint={isMaps ? 'Google Maps returns up to 20 places per page, about 60 per search.' : undefined}>
            <input id="mp" type="number" min={1} max={200} className="input" value={f.max_pages} onChange={(e) => set('max_pages', e.target.value)} />
          </Field>
          <Field label="Crawl depth" id="depth" hint="2 also opens each result’s detail page (slower, richer). Not used by Google Maps.">
            <input id="depth" type="number" min={1} max={3} className="input" value={f.depth} onChange={(e) => set('depth', e.target.value)} />
          </Field>
          <Field label="Delay between requests (s)" id="delay">
            <input id="delay" type="number" min={0} max={30} step={0.5} className="input" value={f.delay} onChange={(e) => set('delay', e.target.value)} />
          </Field>
          <Field label="Date posted" id="dp">
            <select id="dp" className="input" value={f.date_posted} onChange={(e) => set('date_posted', e.target.value)}>
              <option value="any">Any time</option>
              <option value="24h">Last 24 hours</option>
              <option value="7d">Last 7 days</option>
              <option value="30d">Last 30 days</option>
            </select>
          </Field>
          <Field label="Minimum rating" id="minr"><input id="minr" type="number" min={0} step="any" className="input" value={f.min_rating} onChange={(e) => set('min_rating', e.target.value)} /></Field>
          <Field label="Minimum price" id="minp"><input id="minp" type="number" min={0} step="any" className="input" value={f.min_price} onChange={(e) => set('min_price', e.target.value)} /></Field>
          <Field label="Maximum price" id="maxp"><input id="maxp" type="number" min={0} step="any" className="input" value={f.max_price} onChange={(e) => set('max_price', e.target.value)} /></Field>
          <label className="flex items-start gap-2 sm:col-span-2">
            <input type="checkbox" className="mt-1" checked={f.render_js} onChange={(e) => set('render_js', e.target.checked)} />
            <span>
              <span className="text-sm font-medium">Render JavaScript (headless Chromium)</span>
              <span className="hint block">Needed for pages that build their content in the browser. Much slower. Not used by Google Maps.</span>
            </span>
          </label>
          <div className="sm:col-span-2">
            <Field label="Start URL" id="url" hint="Required for the generic directory source.">
              <input id="url" className="input" value={f.start_url} onChange={(e) => set('start_url', e.target.value)} />
            </Field>
          </div>
          <div className="sm:col-span-2">
            <Field label="CSS selectors (JSON)" id="sel" hint={'Generic source only. Use "css@attr" to read an attribute.'}>
              <textarea id="sel" className="input h-24"
                placeholder={'{"item": "div.listing", "title": "h2 a", "source_url": "h2 a@href", "city": ".city", "next": "a.next@href"}'}
                value={f.selectors} onChange={(e) => set('selectors', e.target.value)} />
            </Field>
          </div>
          <div className="sm:col-span-2">
            <Field label="Custom filters (JSON)" id="cf"
              hint={isMaps ? 'Google Maps: {"latitude": 21.1458, "longitude": 79.0882} plus a radius searches around that point. Other keys are stored on each record.'
                : 'Stored in the job and copied into each record’s raw attributes.'}>
              <textarea id="cf" className="input h-16" placeholder='{"segment": "q4-research"}' value={f.filters} onChange={(e) => set('filters', e.target.value)} />
            </Field>
          </div>
        </div>
      </details>

      {error && <p role="alert" className="rounded bg-danger-soft p-3 text-sm text-danger">{error}</p>}
      <div className="flex gap-2">
        <button className="btn-primary" disabled={busy || missingKey}>{busy ? 'Starting…' : 'Start scraping'}</button>
        <button type="button" className="btn-ghost" onClick={() => nav('/data')}>Cancel</button>
      </div>
    </form>
  )
}