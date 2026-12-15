import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { AdminDashboardSkeleton, PageSessionSkeleton } from './Skeletons'

export function StudentRoute({ children, requireNoTeam = false }) {
  const { user, loading } = useAuth()
  const location = useLocation()

  if (loading) return <PageSessionSkeleton />

  if (!user || user.role !== 'student') {
    return <Navigate to="/login" state={{ from: location }} replace />
  }

  if (requireNoTeam && user.has_submitted_team) {
    return <Navigate to="/status" replace />
  }

  return children
}

export function AdminRoute({ children }) {
  const { user, loading } = useAuth()
  const location = useLocation()

  if (loading) return <AdminDashboardSkeleton />

  if (!user || user.role !== 'admin') {
    return <Navigate to="/admin/login" state={{ from: location }} replace />
  }

  return children
}
