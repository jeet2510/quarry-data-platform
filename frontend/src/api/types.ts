export type Role = 'user' | 'admin'
export interface User { id: string; email: string; role: Role; is_active: boolean; created_at: string }
export interface AdminUser extends User { total_jobs: number; total_records: number; avg_quality: number | null }

export type JobStatus = 'pending' | 'running' | 'completed' | 'failed'
export interface Job {
  id: string; user_id: string; owner_email: string | null; name: string | null; source: string; status: JobStatus
  location_params: Record<string, unknown>; category_params: Record<string, unknown>; extra_factors: Record<string, unknown>
  records_found: number; progress: number
  created_at: string; started_at: string | null; completed_at: string | null; error_log: string | null
}

export interface Entity {
  id: string; job_id: string | null; user_id: string; owner_email: string | null
  title: string; category: string | null; sub_category: string | null
  country: string | null; state: string | null; city: string | null; postal_code: string | null
  latitude: number | null; longitude: number | null; rating: number | null; review_count: number | null
  price_numeric: number | null; currency: string | null
  contact_email: string | null; contact_phone: string | null; website_url: string | null; source_url: string | null
  raw_attributes: Record<string, unknown>; content_hash: string; data_quality_score: number
  scraped_at: string; is_imported: boolean
}
export type EntityEdit = Partial<Pick<Entity,
  'title' | 'category' | 'sub_category' | 'country' | 'state' | 'city' | 'postal_code' | 'rating' |
  'price_numeric' | 'currency' | 'contact_email' | 'contact_phone' | 'website_url'>>

export interface Page<T> { items: T[]; total: number; page: number; page_size: number }

export interface DataFilters {
  q?: string; job_id?: string; user_id?: string; category?: string; country?: string; city?: string
  min_quality?: number; date_from?: string; date_to?: string
}
export interface Facets { categories: string[]; countries: string[]; cities: string[] }
export interface Source { id: string; label: string; description: string }

export interface ImportReport {
  filename: string; dry_run: boolean; total_rows: number; inserted: number; skipped: number; errors: number
  mapped_columns: Record<string, string>; unmapped_columns: string[]
  error_rows: { row: number; errors: string[] }[]
}

export interface JobPayload {
  name?: string; source: string
  location: { country?: string; state?: string; city?: string; postal_code?: string; radius_km?: number }
  category: { category?: string; sub_category?: string; keywords: string[]; exclude_keywords: string[] }
  extra: {
    max_results: number; max_pages: number; depth: number; request_delay_seconds: number; render_js: boolean
    date_posted?: string; min_rating?: number; min_price?: number; max_price?: number
    start_url?: string; selectors?: Record<string, string>; filters: Record<string, unknown>
  }
}
export type ExportFormat = 'csv' | 'json' | 'xlsx' | 'parquet'
