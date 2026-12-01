import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth/AuthContext'

const link = ({ isActive }: { isActive: boolean }) =>
  `block rounded-md px-3 py-2 text-sm font-medium ${isActive ? 'bg-brand text-white' : 'text-ink hover:bg-brand-soft'}`

export default function Layout() {
  const { user, logout } = useAuth()
  const nav = useNavigate()
  return (
    <div className="flex min-h-screen flex-col md:flex-row">
      <aside className="border-b border-paper-line bg-paper-raised p-4 md:w-60 md:border-b-0 md:border-r">
        <div className="mb-5 px-3 text-xl font-bold tracking-tight text-brand">Datatrawl</div>
        <nav className="flex gap-1 md:flex-col" aria-label="Main">
          <NavLink to="/jobs/new" className={link}>New scrape job</NavLink>
          <NavLink to="/data" className={link}>My data and jobs</NavLink>
          <NavLink to="/settings" className={link}>Settings</NavLink>
          {user?.role === 'admin' && <NavLink to="/admin" className={link}>Admin control center</NavLink>}
        </nav>
        <div className="mt-6 hidden border-t border-paper-line px-3 pt-4 text-sm md:block">
          <div className="truncate font-medium">{user?.email}</div>
          <div className="mb-3 text-xs text-ink-soft">{user?.role === 'admin' ? 'Administrator' : 'Standard user'}</div>
          <button className="btn-ghost w-full" onClick={() => { logout(); nav('/login') }}>Sign out</button>
        </div>
      </aside>
      <main className="min-w-0 flex-1 p-4 md:p-8"><Outlet /></main>
    </div>
  )
}
