import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowLeft, Crown, ExternalLink, Lock, Mail, RefreshCw, ShieldCheck, Trash2 } from 'lucide-react'
import { api } from '../../services/api'
import { formatCgpaDisplay } from '../../services/validation'
import { TeamDetailsSkeleton } from '../../components/Skeletons'
import AlertBanner from '../../components/AlertBanner'
import ConfirmDialog from '../../components/ConfirmDialog'

export default function AdminTeamDetailsPage() {
  const { teamId } = useParams()
  const navigate = useNavigate()
  const [team, setTeam] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [retrying, setRetrying] = useState(false)
  const [retryMessage, setRetryMessage] = useState('')
  const [clearOpen, setClearOpen] = useState(false)
  const [clearing, setClearing] = useState(false)

  const loadTeam = useCallback(() => {
    setLoading(true)
    api
      .getAdminTeamDetails(teamId)
      .then(setTeam)
      .catch((err) => setError(err.message || 'Unable to load team details.'))
      .finally(() => setLoading(false))
  }, [teamId])

  useEffect(() => {
    loadTeam()
  }, [loadTeam])

  const handleRetryTeamEmails = async () => {
    setRetrying(true)
    setRetryMessage('')
    try {
      const res = await api.retryTeamEmails(teamId)
      setRetryMessage(
        `Processed ${res.attempted_now} pending/failed recipient(s): ${res.sent_now} sent, ${res.failed_now} failed (${res.skipped_already_sent} already-sent skipped).`
      )
      loadTeam()
    } catch (err) {
      setRetryMessage(err.message || 'Unable to send confirmation emails.')
    } finally {
      setRetrying(false)
    }
  }

  const handleConfirmClear = async () => {
    setClearing(true)
    setError('')
    try {
      const res = await api.clearAdminTeam(teamId)
      navigate('/admin/teams', {
        replace: true,
        state: { clearedMessage: res.message },
      })
    } catch (err) {
      setError(err.message || 'Failed to clear team.')
      setClearing(false)
      setClearOpen(false)
    }
  }

  if (loading) return <TeamDetailsSkeleton />
  if (error) {
    return (
      <div className="mx-auto max-w-5xl p-6 space-y-4">
        <AlertBanner type="error">{error}</AlertBanner>
        <Link to="/admin/teams" className="text-sm font-bold text-blue-700 hover:underline">
          ← Back to Teams
        </Link>
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8 space-y-6">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <Link
          to="/admin/teams"
          className="inline-flex items-center gap-1.5 text-sm font-bold text-[#010D47] hover:text-[#FF6600] transition"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Team Management
        </Link>
        <button
          type="button"
          onClick={() => setClearOpen(true)}
          className="inline-flex items-center gap-1.5 rounded-xl border border-red-200 bg-red-50 px-4 py-2 text-xs font-bold text-red-700 hover:bg-red-100 transition cursor-pointer"
        >
          <Trash2 className="h-4 w-4" />
          Clear Team
        </button>
      </div>

      <div className="rounded-3xl border border-slate-200 bg-white shadow-sm overflow-hidden">
        <div className="bg-[#010D47] px-6 py-6 text-white sm:px-8 border-b border-[#00FFFF]/25">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <div className="inline-flex items-center gap-1.5 rounded-full border border-[#00FFFF]/40 bg-white/10 px-3 py-1 text-xs font-bold text-[#00FFFF] mb-2">
                <Lock className="h-3.5 w-3.5" />
                Submitted &amp; Locked
              </div>
              <h1 className="text-2xl sm:text-3xl font-extrabold text-white">
                Team {team.team_number}
              </h1>
              <p className="text-sm text-slate-200 mt-1">
                {team.team_size} Members • Sections:{' '}
                {[...new Set((team.members || []).map((m) => m.section))].join(', ')} • Submitted{' '}
                {new Date(team.submitted_at).toLocaleString()}
              </p>
              <p className="text-xs font-semibold text-[#00FFFF] mt-1">
                Faculty Mentor:{' '}
                {team.allocated_faculty_name
                  ? `${team.allocated_faculty_name} (${team.allocated_faculty_code || ''})`
                  : 'Unallocated — assign in Faculty Management'}
              </p>
            </div>
            <div className="w-full sm:w-auto rounded-2xl bg-white/10 border border-[#00FFFF]/25 px-4 py-3 text-left sm:text-right">
              <p className="text-[11px] uppercase text-[#00FFFF] font-semibold">
                Team Leader
              </p>
              <p className="text-sm font-bold text-white">{team.leader_name}</p>
              <p className="text-xs text-slate-200">
                {team.leader_registration_number}
              </p>
            </div>
          </div>
        </div>

        <div className="p-4 sm:p-8 space-y-6">
          {/* Mobile Member Cards (< 768px) */}
          <div className="md:hidden space-y-3">
            {team.members.map((m) => (
              <div
                key={m.id}
                className={`rounded-2xl border p-4 space-y-2 ${
                  m.is_leader ? 'border-[#010D47]/30 bg-blue-50/40' : 'border-slate-200 bg-white'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5 font-bold text-sm text-[#010D47] min-w-0">
                    {m.is_leader && <Crown className="h-4 w-4 text-amber-500 shrink-0" />}
                    <span className="truncate">#{m.member_order} {m.student_name}</span>
                  </div>
                  <span className="font-mono text-xs font-bold text-[#010D47] shrink-0">
                    {m.registration_number}
                  </span>
                </div>
                <div className="grid grid-cols-3 gap-2 text-xs text-slate-600">
                  <span>{m.gender}</span>
                  <span className="font-semibold text-[#010D47]">Sec: {m.section}</span>
                  <span className="font-semibold text-[#010D47]">CGPA: {m.cgpa_display || formatCgpaDisplay(m.cgpa)}</span>
                </div>
                <div className="text-xs text-slate-600 break-all space-y-0.5">
                  <div>{m.mobile_number}</div>
                  <div>{m.email}</div>
                </div>
                <div className="flex flex-wrap gap-4 text-xs pt-1">
                  <a href={m.github_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-semibold text-blue-700 hover:underline">
                    GitHub <ExternalLink className="h-3 w-3" />
                  </a>
                  <a href={m.linkedin_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 font-semibold text-blue-700 hover:underline">
                    LinkedIn <ExternalLink className="h-3 w-3" />
                  </a>
                </div>
              </div>
            ))}
          </div>

          <div className="hidden md:block overflow-x-auto rounded-2xl border border-slate-200">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-[#010D47] text-white">
                <tr className="text-left text-xs font-bold uppercase tracking-wider">
                  <th className="px-4 py-3">#</th>
                  <th className="px-4 py-3">Student Name</th>
                  <th className="px-4 py-3">Reg. No</th>
                  <th className="px-4 py-3">Gender</th>
                  <th className="px-4 py-3">Section</th>
                  <th className="px-4 py-3">CGPA</th>
                  <th className="px-4 py-3">Mobile</th>
                  <th className="px-4 py-3">Email</th>
                  <th className="px-4 py-3">Links</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {team.members.map((m) => (
                  <tr key={m.id} className={m.is_leader ? 'bg-blue-50/40' : ''}>
                    <td className="px-4 py-3 font-bold text-slate-700">
                      {m.member_order}
                    </td>
                    <td className="px-4 py-3 font-semibold text-slate-900">
                      <div className="flex items-center gap-1.5">
                        {m.is_leader && (
                          <Crown className="h-4 w-4 text-amber-500 shrink-0" />
                        )}
                        <span>{m.student_name}</span>
                      </div>
                    </td>
                    <td className="px-4 py-3 font-mono text-xs font-bold text-slate-800">
                      {m.registration_number}
                    </td>
                    <td className="px-4 py-3">{m.gender}</td>
                    <td className="px-4 py-3 font-semibold">{m.section}</td>
                    <td className="px-4 py-3 font-semibold">
                      {m.cgpa_display || formatCgpaDisplay(m.cgpa)}
                    </td>
                    <td className="px-4 py-3 text-xs">{m.mobile_number}</td>
                    <td className="px-4 py-3 text-xs">{m.email}</td>
                    <td className="px-4 py-3 text-xs space-y-1">
                      <div>
                        <a
                          href={m.github_url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 font-semibold text-blue-700 hover:underline"
                        >
                          GitHub <ExternalLink className="h-3 w-3" />
                        </a>
                      </div>
                      <div>
                        <a
                          href={m.linkedin_url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 font-semibold text-blue-700 hover:underline"
                        >
                          LinkedIn <ExternalLink className="h-3 w-3" />
                        </a>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Individual Confirmation Email Delivery Status */}
          <div className="rounded-2xl border border-slate-200 bg-[#F5F7FC] p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <Mail className="h-5 w-5 text-[#010D47]" />
                <div>
                  <h2 className="text-sm sm:text-base font-bold text-[#010D47]">
                    Individual Confirmation Email Status
                  </h2>
                  {team.email_summary && (
                    <p className="text-xs text-slate-600">
                      {team.email_summary.sent_count} Successful | {team.email_summary.failed_count} Failed
                      {team.email_summary.pending_count > 0
                        ? ` | ${team.email_summary.pending_count} Pending`
                        : ''}
                    </p>
                  )}
                </div>
              </div>

              <button
                type="button"
                disabled={
                  retrying ||
                  (team.email_logs?.length > 0 &&
                    team.email_summary?.failed_count === 0 &&
                    team.email_summary?.pending_count === 0)
                }
                onClick={handleRetryTeamEmails}
                className="btn-primary py-2 px-4 text-xs disabled:bg-slate-200 disabled:text-slate-500"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                {retrying
                  ? 'Sending...'
                  : team.email_logs?.length
                  ? 'Send / Retry Failed Emails'
                  : 'Send Confirmation Emails'}
              </button>
            </div>

            {retryMessage && <AlertBanner type="info">{retryMessage}</AlertBanner>}

            {team.email_logs && team.email_logs.length > 0 ? (
              <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
                <table className="min-w-full divide-y divide-slate-200 text-xs">
                  <thead className="bg-slate-50 text-left font-bold uppercase tracking-wider text-slate-600">
                    <tr>
                      <th className="px-3 py-2.5">Recipient</th>
                      <th className="px-3 py-2.5">Email Address</th>
                      <th className="px-3 py-2.5">Status</th>
                      <th className="px-3 py-2.5">Attempts</th>
                      <th className="px-3 py-2.5">Details</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200">
                    {team.email_logs.map((log) => (
                      <tr key={log.id}>
                        <td className="px-3 py-2.5 font-semibold text-slate-900">
                          {log.recipient_name}
                        </td>
                        <td className="px-3 py-2.5 font-mono text-slate-700">
                          {log.recipient_email}
                        </td>
                        <td className="px-3 py-2.5">
                          <span
                            className={`inline-flex rounded-full px-2.5 py-0.5 font-bold ${
                              log.status === 'SENT'
                                ? 'bg-emerald-100 text-emerald-800'
                                : log.status === 'FAILED'
                                ? 'bg-red-100 text-red-800'
                                : 'bg-amber-100 text-amber-800'
                            }`}
                          >
                            {log.status}
                          </span>
                        </td>
                        <td className="px-3 py-2.5 text-slate-700">{log.attempts}</td>
                        <td className="px-3 py-2.5 text-slate-600">
                          {log.status === 'SENT' && log.sent_at
                            ? `Sent ${new Date(log.sent_at).toLocaleString()}`
                            : log.error_message || 'Pending delivery'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="text-xs text-slate-500">
                No confirmation emails have been sent for this team yet.
              </p>
            )}
          </div>

          {team.terms_acceptance && (
            <div className="flex items-start gap-3 rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-xs sm:text-sm text-emerald-900">
              <ShieldCheck className="h-5 w-5 text-emerald-600 shrink-0 mt-0.5" />
              <div>
                <p className="font-bold">
                  Terms Acceptance Timestamp:{' '}
                  {new Date(team.terms_acceptance.accepted_at).toLocaleString()}
                </p>
                <p className="mt-1">{team.terms_acceptance.confirmation_text}</p>
              </div>
            </div>
          )}
        </div>
      </div>
      <ConfirmDialog
        open={clearOpen}
        title={`Clear Team ${team.team_number}?`}
        message={`Clearing Team ${team.team_number} will remove this active team registration and release its ${team.team_size} student(s) (${team.members.map((m) => m.registration_number).join(', ')}) back to Not Registered status so they can form another team. Student records will NOT be deleted.`}
        confirmText={clearing ? 'Clearing...' : `Yes, Clear ${team.team_number}`}
        onConfirm={handleConfirmClear}
        onCancel={() => {
          if (!clearing) setClearOpen(false)
        }}
        loading={clearing}
      />
    </div>
  )
}
