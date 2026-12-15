import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Lock, Shield, ArrowRight } from 'lucide-react'
import { useAuth } from '../../context/AuthContext'
import AlertBanner from '../../components/AlertBanner'

export default function AdminLoginPage() {
  const { user, loginAdmin } = useAuth()
  const navigate = useNavigate()

  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    if (user?.role === 'admin') {
      navigate('/admin/dashboard', { replace: true })
    } else if (user?.role === 'student') {
      navigate('/rules', { replace: true })
    }
  }, [user, navigate])

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    if (!username.trim() || !password) {
      setError('Enter administrator username and password.')
      return
    }
    setSubmitting(true)
    try {
      await loginAdmin(username.trim(), password)
      navigate('/admin/dashboard', { replace: true })
    } catch (err) {
      setError(err.message || 'Invalid administrator credentials.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="mx-auto max-w-md px-4 py-14">
      <div className="rounded-3xl border border-slate-200 bg-white p-8 shadow-xl">
        <div className="flex items-center gap-3 mb-6">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#010D47] text-[#00FFFF] shadow-sm">
            <Shield className="h-6 w-6" />
          </div>
          <div>
            <h1 className="text-xl font-extrabold text-[#010D47]">
              Administrator Login
            </h1>
            <p className="text-xs font-medium text-slate-500">
              Authorized College Coordinators Only
            </p>
          </div>
        </div>

        {error && (
          <AlertBanner type="error" className="mb-5">
            {error}
          </AlertBanner>
        )}

        <form onSubmit={handleSubmit} autoComplete="off" className="space-y-4">
          <div>
            <label
              htmlFor="admin-user"
              className="block text-xs font-bold uppercase tracking-wide text-[#010D47] mb-1.5"
            >
              Username or Email
            </label>
            <input
              id="admin-user"
              name="portal_admin_identifier"
              type="text"
              autoComplete="off"
              data-lpignore="true"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="Enter administrator username or email"
              className="w-full rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm text-[#010D47] focus:border-[#010D47] focus:outline-none focus:ring-2 focus:ring-[#00FFFF]/30"
            />
          </div>

          <div>
            <label
              htmlFor="admin-pass"
              className="block text-xs font-bold uppercase tracking-wide text-[#010D47] mb-1.5"
            >
              Password
            </label>
            <div className="relative">
              <input
                id="admin-pass"
                name="portal_admin_secret"
                type="password"
                autoComplete="new-password"
                data-lpignore="true"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter administrator password"
                className="w-full rounded-xl border border-slate-300 bg-white px-4 py-2.5 pr-10 text-sm text-[#010D47] focus:border-[#010D47] focus:outline-none focus:ring-2 focus:ring-[#00FFFF]/30"
              />
              <Lock className="h-4 w-4 text-slate-400 absolute right-3.5 top-3" />
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full btn-primary py-3"
          >
            {submitting ? 'Signing in...' : 'Sign In as Administrator'}
            <ArrowRight className="h-4 w-4" />
          </button>
        </form>

        <div className="mt-6 border-t border-slate-200 pt-4 text-center text-xs text-slate-500">
          <Link to="/login" className="font-bold text-[#010D47] hover:text-[#FF6600] transition">
            ← Back to Student Login
          </Link>
        </div>
      </div>
    </div>
  )
}
