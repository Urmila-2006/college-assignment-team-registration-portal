import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { GraduationCap, Loader2, UserCheck, ArrowRight } from 'lucide-react'
import { useAuth } from '../../context/AuthContext'
import { REG_NO_REGEX, normalizeRegNo, validateDobValue } from '../../services/validation'
import AlertBanner from '../../components/AlertBanner'
import DobInput from '../../components/DobInput'

export default function StudentLoginPage() {
  const { user, loading, portalStatus, checkPortalStatus, loginStudent } = useAuth()
  const navigate = useNavigate()

  const [registrationNumber, setRegistrationNumber] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    checkPortalStatus()
  }, [checkPortalStatus])

  useEffect(() => {
    if (loading) return
    if (user?.role === 'student' && portalStatus?.available) {
      if (user.has_submitted_team) navigate('/status', { replace: true })
      else navigate('/rules', { replace: true })
    } else if (user?.role === 'admin') {
      navigate('/admin/dashboard', { replace: true })
    }
  }, [user, loading, portalStatus, navigate])

  const portalStopped = Boolean(portalStatus && !portalStatus.available)

  const [dobError, setDobError] = useState('')

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (submitting || portalStopped) return
    setError('')
    setDobError('')

    const reg = normalizeRegNo(registrationNumber)
    if (!reg || !password) {
      setError('Please enter both your College Registration Number and Date of Birth.')
      return
    }
    if (!REG_NO_REGEX.test(reg)) {
      setError('Enter a valid 10-character registration number (e.g., 24091A0501).')
      return
    }

    const dobValidation = validateDobValue(password)
    if (!dobValidation.valid) {
      setDobError(dobValidation.error)
      setError(dobValidation.error)
      return
    }

    setSubmitting(true)
    try {
      const loggedUser = await loginStudent(reg, password)
      if (loggedUser.has_submitted_team) {
        navigate('/status', { replace: true })
      } else {
        navigate('/rules', { replace: true })
      }
    } catch (err) {
      setError(err.message || 'Login failed. Please check your credentials.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="mx-auto max-w-6xl px-3 py-6 sm:px-6 sm:py-10 lg:px-8">
      <div className="grid grid-cols-1 overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-xl lg:grid-cols-12">
        {/* Left Hero Panel */}
        <div className="flex flex-col justify-center gap-6 sm:gap-8 bg-[#010D47] p-6 sm:p-8 text-white lg:col-span-6 lg:p-12">
          <div>
            <div className="inline-flex items-center gap-2 rounded-full border border-[#00FFFF]/35 bg-white/10 px-3.5 py-1.5 text-xs font-semibold text-[#00FFFF] mb-6">
              <GraduationCap className="h-4 w-4" />
              Official College Academic Portal
            </div>
            <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl leading-tight text-white">
              Assignment Team Registration
            </h1>
            <p className="mt-4 text-sm sm:text-base text-slate-200 leading-relaxed">
              Sign in with your pre-registered College Registration Number to
              form your 2 to 4 member project team, verify teammate records, and
              receive an official locked team ID.
            </p>
          </div>

          <div className="flex items-start gap-3 rounded-2xl border border-[#00FFFF]/25 bg-white/8 p-4">
            <UserCheck className="h-5 w-5 text-[#00FFFF] shrink-0 mt-0.5" />
            <div className="text-xs sm:text-sm">
              <p className="font-bold text-white">First-Time Student Login</p>
              <p className="text-slate-200 mt-1 leading-relaxed">
                Use your Registration Number (e.g.{' '}
                <code className="rounded bg-[#010A38] border border-[#00FFFF]/30 px-1.5 py-0.5 font-mono text-xs text-[#00FFFF]">
                  2X091A05XX
                </code>
                ) and your Date of Birth in{' '}
                <code className="rounded bg-[#010A38] border border-[#00FFFF]/30 px-1.5 py-0.5 font-mono text-xs text-[#00FFFF]">
                  DD/MM/YYYY
                </code>{' '}
                format (e.g.{' '}
                <code className="rounded bg-[#010A38] border border-[#00FFFF]/30 px-1.5 py-0.5 font-mono text-xs text-[#00FFFF]">
                  08/05/2005
                </code>
                ).
              </p>
            </div>
          </div>
        </div>

        {/* Right Login Form */}
        <div className="p-6 sm:p-8 lg:col-span-6 lg:p-12 flex flex-col justify-center bg-white">
          <div className="mb-6">
            <h2 className="text-2xl font-extrabold text-[#010D47]">Student Login</h2>
            <p className="mt-1 text-sm text-slate-500">
              Enter your college registration number and Date of Birth (DD/MM/YYYY) to continue.
            </p>
          </div>

          {portalStopped ? (
            <AlertBanner type="warning" title="Portal Unavailable" className="mb-5">
              {portalStatus.message ||
                'The Student Portal is currently unavailable. Please contact the administrator or try again later.'}
            </AlertBanner>
          ) : (
            error && (
              <AlertBanner type="error" className="mb-5">
                {error}
              </AlertBanner>
            )
          )}

          <form onSubmit={handleSubmit} autoComplete="off" className="space-y-5">
            <div>
              <label
                htmlFor="reg_no"
                className="block text-xs font-bold uppercase tracking-wide text-[#010D47] mb-1.5"
              >
                User ID (College Registration Number)
              </label>
              <input
                id="reg_no"
                name="student_registration_number"
                type="text"
                autoComplete="off"
                data-lpignore="true"
                data-form-type="other"
                disabled={portalStopped}
                value={registrationNumber}
                onChange={(e) =>
                  setRegistrationNumber(e.target.value.toUpperCase())
                }
                placeholder="e.g., 2X091A05XX"
                className="w-full rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-medium text-[#010D47] placeholder:text-slate-400 focus:border-[#010D47] focus:outline-none focus:ring-2 focus:ring-[#00FFFF]/30 disabled:bg-slate-100 disabled:cursor-not-allowed"
              />
            </div>

            <DobInput
              id="dob"
              name="student_dob_credential"
              label="Date of Birth *"
              placeholder="DD/MM/YYYY"
              value={password}
              externalError={dobError}
              disabled={portalStopped}
              onChange={(formattedDob) => {
                setPassword(formattedDob)
                if (dobError) setDobError('')
              }}
            />

            <button
              type="submit"
              disabled={submitting || portalStopped}
              aria-busy={submitting}
              className="w-full btn-primary py-3 text-sm disabled:opacity-75 disabled:cursor-not-allowed"
            >
              {submitting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Signing in...
                </>
              ) : (
                <>
                  Sign In to Portal
                  <ArrowRight className="h-4 w-4" />
                </>
              )}
            </button>
          </form>

          <div className="mt-8 border-t border-slate-200 pt-5 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
            <span>Are you a faculty or portal administrator?</span>
            <Link
              to="/admin/login"
              className="font-bold text-[#010D47] hover:text-[#FF6600] transition"
            >
              Admin Login →
            </Link>
          </div>
        </div>
      </div>
    </div>
  )
}
