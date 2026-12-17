import { Link, Navigate, useLocation } from 'react-router-dom'
import { AlertTriangle, RefreshCw } from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { AdminDashboardSkeleton, PageSessionSkeleton } from './Skeletons'

const DEFAULT_MAINTENANCE_MSG =
  'The Student Portal is currently unavailable. Please contact the administrator or try again later.'

export function StudentRoute({ children, requireNoTeam = false }) {
  const { user, loading, portalStatus, refreshSession } = useAuth()
  const location = useLocation()

  if (loading) return <PageSessionSkeleton />

  if (portalStatus && !portalStatus.available) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#F5F7FC] px-4 py-12">
        <div className="max-w-lg w-full rounded-3xl border border-red-200 bg-white p-8 shadow-lg text-center space-y-5">
          <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-red-100 text-red-700">
            <AlertTriangle className="h-7 w-7" />
          </div>
          <div className="space-y-2">
            <h1 className="text-xl font-extrabold text-[#010D47]">
              Student Portal Unavailable
            </h1>
            <p className="text-sm text-slate-600 leading-relaxed">
              {portalStatus.message || DEFAULT_MAINTENANCE_MSG}
            </p>
          </div>
          <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
            <button
              type="button"
              onClick={() => refreshSession()}
              className="btn-primary py-2.5 px-5 text-xs sm:text-sm"
            >
              <RefreshCw className="h-4 w-4" />
              Check Availability
            </button>
            <Link
              to="/admin/login"
              className="btn-secondary py-2.5 px-5 text-xs sm:text-sm"
            >
              Admin Login →
            </Link>
          </div>
        </div>
      </div>
    )
  }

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
