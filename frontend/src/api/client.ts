import axios, { AxiosError } from 'axios'
import type {
  AdminUser, DataFilters, Entity, EntityEdit, ExportFormat, Facets, ImportReport, Job, JobPayload, Page, Source, User,
} from './types'

const TOKEN_KEY = 'datatrawl.token'
export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (t: string) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
}

export const api = axios.create({ baseURL: '/api' })

api.interceptors.request.use((cfg) => {
  const token = tokenStore.get()
  if (token) cfg.headers.Authorization = `Bearer ${token}`
  return cfg
})

api.interceptors.response.use(
  (r) => r,
  (err: AxiosError) => {
    const isLogin = err.config?.url?.includes('/auth/login')
    if (err.response?.status === 401 && !isLogin) {
      tokenStore.clear()
      if (window.location.pathname !== '/login') window.location.assign('/login')
    }
    return Promise.reject(err)
  },
)

/** Turn any thrown value (incl. FastAPI 422 detail arrays) into one readable sentence. */
export function errorMessage(err: unknown): string {
  if (axios.isAxiosError(err)) {
    const detail = (err.response?.data as { detail?: unknown } | undefined)?.detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail)) {
      return detail.map((d: { loc?: string[]; msg?: string }) => `${(d.loc ?? []).slice(1).join('.')}: ${d.msg}`).join('; ')
    }
    if (err.code === 'ERR_NETWORK') return 'Cannot reach the server. Check that the backend is running.'
    return err.message
  }
  return err instanceof Error ? err.message : 'Something went wrong'
}

const clean = (f: Record<string, unknown>) =>
  Object.fromEntries(Object.entries(f).filter(([, v]) => v !== undefined && v !== '' && v !== null))

export interface AuthResult { access_token: string; user: User }

export const Auth = {
  login: async (email: string, password: string) => {
    const form = new URLSearchParams({ username: email, password })
    return (await api.post<AuthResult>('/auth/login', form)).data
  },
  register: async (email: string, password: string) => (await api.post<AuthResult>('/auth/register', { email, password })).data,
  me: async () => (await api.get<User>('/auth/me')).data,
}

export const Jobs = {
  sources: async () => (await api.get<Source[]>('/jobs/sources')).data,
  list: async (params: { user_id?: string } = {}) => (await api.get<Job[]>('/jobs', { params: clean(params) })).data,
  create: async (payload: JobPayload) => (await api.post<Job>('/jobs', payload)).data,
  remove: async (id: string) => { await api.delete(`/jobs/${id}`) },
}

export const Data = {
  list: async (f: DataFilters, page: number, pageSize: number, sortBy: string, sortDir: 'asc' | 'desc') =>
    (await api.get<Page<Entity>>('/data', { params: { ...clean({ ...f }), page, page_size: pageSize, sort_by: sortBy, sort_dir: sortDir } })).data,
  facets: async (f: DataFilters) => (await api.get<Facets>('/data/facets', { params: clean({ user_id: f.user_id }) })).data,
  update: async (id: string, body: EntityEdit) => (await api.patch<Entity>(`/data/${id}`, body)).data,
  remove: async (id: string) => { await api.delete(`/data/${id}`) },
  bulkDelete: async (ids: string[]) => (await api.post<{ deleted: number }>('/data/bulk-delete', { ids })).data,
  import: async (file: File, dryRun: boolean, mapping?: string) => {
    const form = new FormData()
    form.append('file', file)
    form.append('dry_run', String(dryRun))
    if (mapping?.trim()) form.append('mapping', mapping)
    return (await api.post<ImportReport>('/data/import', form)).data
  },
  export: async (format: ExportFormat, f: DataFilters, sortBy: string, sortDir: string) => {
    const res = await api.get<Blob>('/data/export', {
      params: { ...clean({ ...f }), format, sort_by: sortBy, sort_dir: sortDir }, responseType: 'blob',
    })
    const name = /filename="?([^"]+)"?/.exec(String(res.headers['content-disposition'] ?? ''))?.[1] ?? `datatrawl.${format}`
    const url = URL.createObjectURL(res.data)
    const a = Object.assign(document.createElement('a'), { href: url, download: name })
    document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url)
    return Number(res.headers['x-row-count'] ?? 0)
  },
}

export const Admin = {
  users: async () => (await api.get<AdminUser[]>('/admin/users')).data,
  updateUser: async (id: string, body: { role?: 'user' | 'admin'; is_active?: boolean }) =>
    (await api.patch<AdminUser>(`/admin/users/${id}`, body)).data,
  stats: async () => (await api.get<{ users: number; active_users: number; jobs: Record<string, number>; records: number; avg_quality: number | null }>('/admin/stats')).data,
}
export interface KeyStatus { google_maps: { configured: boolean; last4: string | null } }

export const Settings = {
  keys: async () => (await api.get<KeyStatus>('/settings/api-keys')).data,
  setGoogleMaps: async (key: string) => (await api.put<KeyStatus>('/settings/api-keys/google-maps', { key })).data,
  removeGoogleMaps: async () => (await api.delete<KeyStatus>('/settings/api-keys/google-maps')).data,
}