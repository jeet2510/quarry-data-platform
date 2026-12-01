import { Navigate, Route, Routes } from 'react-router-dom'
import { homeFor, RequireAuth, useAuth } from './auth/AuthContext'
import Layout from './components/Layout'
import AdminPage from './pages/Admin'
import Explorer from './pages/Explorer'
import Login from './pages/Login'
import NewJob from './pages/NewJob'
import SettingsPage from './pages/Settings'
function Home() {
  const { user, loading } = useAuth()
  if (loading) return null
  return <Navigate to={user ? homeFor(user.role) : '/login'} replace />
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<RequireAuth><Layout /></RequireAuth>}>
        <Route path="/jobs/new" element={<NewJob />} />
        <Route path="/data" element={<Explorer />} />
        <Route path="/admin" element={<RequireAuth role="admin"><AdminPage /></RequireAuth>} />
        <Route path="/settings" element={<SettingsPage />} />
      </Route>
      <Route path="*" element={<Home />} />
    </Routes>
  )
}
