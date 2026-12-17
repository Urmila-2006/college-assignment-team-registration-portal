import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  FileSpreadsheet,
  GraduationCap,
  Layers,
  Loader2,
  Mail,
  Play,
  RefreshCw,
  Send,
  Server,
  ShieldCheck,
  Square,
  Upload,
  UserCheck,
  UserMinus,
  Users,
} from 'lucide-react'
import { api } from '../../services/api'
import { EMAIL_REGEX, normalizeEmail } from '../../services/validation'
import { AdminDashboardSkeleton } from '../../components/Skeletons'
import AlertBanner from '../../components/AlertBanner'
import ConfirmDialog from '../../components/ConfirmDialog'

export default function AdminDashboardPage() {
  const [stats, setStats] = useState(null)
  const [facultyOverview, setFacultyOverview] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [retryingEmails, setRetryingEmails] = useState(false)
  const [sendingAllEmails, setSendingAllEmails] = useState(false)
  const [confirmSendAllOpen, setConfirmSendAllOpen] = useState(false)
  const [retryFeedback, setRetryFeedback] = useState('')
  const [testEmailAddress, setTestEmailAddress] = useState('')
  const [testingSmtp, setTestingSmtp] = useState(false)
  const [smtpFeedback, setSmtpFeedback] = useState(null)
  const [serverStatus, setServerStatus] = useState(null)
  const [serverActionKey, setServerActionKey] = useState('')
  const [serverFeedback, setServerFeedback] = useState(null)
  const [confirmStopTarget, setConfirmStopTarget] = useState(null)

  const loadStats = useCallback(() => {
    setLoading(true)
    Promise.all([
      api.getAdminStats(),
      api.getFacultyOverview().catch(() => null),
      api.getAdminServerStatus().catch(() => null),
    ])
      .then(([stData, facData, srvData]) => {
        setStats(stData)
        setFacultyOverview(facData)
        if (srvData) setServerStatus(srvData)
      })
      .catch((err) => setError(err.message || 'Failed to load dashboard statistics.'))
      .finally(() => setLoading(false))
  }, [])

  const refreshServerStatus = async () => {
    const srvData = await api.getAdminServerStatus().catch(() => null)
    if (srvData) {
      setServerStatus(srvData)
      setStats((prev) =>
        prev
          ? {
              ...prev,
              portal_status: srvData.team_selection_status || srvData.portal_status,
              team_selection_status: srvData.team_selection_status || srvData.portal_status,
              faculty_selection_status: srvData.faculty_selection_status || 'RUNNING',
            }
          : prev
      )
    }
  }

  const handleStartServerTarget = async (target) => {
    setServerActionKey(`${target}:start`)
    setServerFeedback(null)
    try {
      const res =
        target === 'faculty_selection'
          ? await api.startFacultySelectionServer()
          : await api.startTeamSelectionServer()
      setServerFeedback({ ok: true, message: res.message })
      await refreshServerStatus()
    } catch (err) {
      setServerFeedback({
        ok: false,
        message: err.message || 'Failed to start server.',
      })
    } finally {
      setServerActionKey('')
    }
  }

  const handleConfirmedStopTarget = async () => {
    if (!confirmStopTarget) return
    const target = confirmStopTarget
    setServerActionKey(`${target}:stop`)
    setServerFeedback(null)
    try {
      const res =
        target === 'faculty_selection'
          ? await api.stopFacultySelectionServer()
          : await api.stopTeamSelectionServer()
      setServerFeedback({ ok: true, message: res.message })
      setConfirmStopTarget(null)
      await refreshServerStatus()
    } catch (err) {
      setServerFeedback({
        ok: false,
        message: err.message || 'Failed to stop server.',
      })
      setConfirmStopTarget(null)
    } finally {
      setServerActionKey('')
    }
  }

  useEffect(() => {
    loadStats()
  }, [loadStats])

  const handleRetryFailedEmails = async () => {
    setRetryingEmails(true)
    setRetryFeedback('')
    try {
      const res = await api.retryFailedEmails()
      setRetryFeedback(
        `Retried ${res.teams_processed} team(s): ${res.sent_now} sent, ${res.failed_now} failed (${res.skipped_already_sent} already-sent skipped).`
      )
      loadStats()
    } catch (err) {
      setRetryFeedback(err.message || 'Retry failed.')
    } finally {
      setRetryingEmails(false)
    }
  }

  const handleSendAllTeams = async () => {
    setSendingAllEmails(true)
    setRetryFeedback('')
    try {
      const res = await api.sendAllTeamEmails()
      setConfirmSendAllOpen(false)
      setRetryFeedback(
        `Processed ${res.teams_processed} registered team(s): ${res.sent_now} sent, ${res.failed_now} failed (${res.skipped_already_sent} already-sent skipped).`
      )
      loadStats()
    } catch (err) {
      setConfirmSendAllOpen(false)
      setRetryFeedback(err.message || 'Bulk email send failed.')
    } finally {
      setSendingAllEmails(false)
    }
  }

  const handleTestSmtp = async (e) => {
    if (e) e.preventDefault()
    const trimmed = normalizeEmail(testEmailAddress)
    if (testEmailAddress.trim() && !EMAIL_REGEX.test(trimmed)) {
      setSmtpFeedback({
        ok: false,
        message: 'Enter a valid recipient email address (e.g., name@domain.com).',
      })
      return
    }
    setTestingSmtp(true)
    setSmtpFeedback(null)
    try {
      const res = await api.testAdminSmtp(trimmed || null)
      setSmtpFeedback({ ok: res.ok, message: res.message })
    } catch (err) {
      setSmtpFeedback({ ok: false, message: err.message || 'SMTP test failed.' })
    } finally {
      setTestingSmtp(false)
    }
  }

  if (loading) return <AdminDashboardSkeleton />
  if (error) return <div className="mx-auto max-w-6xl p-6"><AlertBanner type="error">{error}</AlertBanner></div>

  const primaryCards = [
    {
      label: 'Total Students',
      value: stats.total_students,
      icon: Users,
      tone: 'bg-[#010D47] text-[#00FFFF]',
    },
    {
      label: 'Total Teams',
      value: stats.total_teams,
      icon: ShieldCheck,
      tone: 'bg-[#010D47] text-[#00FFFF]',
    },
    {
      label: 'Registered Students',
      value: stats.total_registered_students,
      icon: UserCheck,
      tone: 'bg-emerald-50 text-emerald-700 border border-emerald-200',
    },
    {
      label: 'Not Registered Students',
      value: stats.students_not_registered,
      icon: UserMinus,
      tone: 'bg-[#FF6600]/12 text-[#FF6600] border border-[#FF6600]/30',
    },
  ]

  const progressPct =
    stats.total_students > 0
      ? Math.round((stats.total_registered_students / stats.total_students) * 100)
      : 0

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-[#010D47]">
            Admin Dashboard
          </h1>
          <p className="text-sm text-slate-500">
            Live college registration metrics from PostgreSQL
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <Link
            to="/admin/server"
            className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-bold transition ${
              stats.portal_status === 'STOPPED'
                ? 'border-red-200 bg-red-50 text-red-800 hover:bg-red-100'
                : 'border-emerald-200 bg-emerald-50 text-emerald-800 hover:bg-emerald-100'
            }`}
          >
            <span
              className={`h-2.5 w-2.5 rounded-full ${
                stats.portal_status === 'STOPPED' ? 'bg-red-500' : 'bg-emerald-500'
              }`}
            />
            Student Portal: {stats.portal_status || 'RUNNING'}
          </Link>
          <Link to="/admin/upload" className="btn-secondary py-2 px-4 text-xs sm:text-sm">
            <Upload className="h-4 w-4 text-[#00FFFF]" />
            Upload Students
          </Link>
          <Link to="/admin/reports" className="btn-primary py-2 px-4 text-xs sm:text-sm">
            <FileSpreadsheet className="h-4 w-4" />
            Excel Reports
          </Link>
        </div>
      </div>

      {/* 4 Primary Stat Cards in One Row on Desktop */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {primaryCards.map((card) => {
          const Icon = card.icon
          return (
            <div
              key={card.label}
              className="portal-card flex items-center justify-between p-5 hover:border-[#010D47]/35 transition"
            >
              <div>
                <p className="text-xs font-bold uppercase tracking-wide text-slate-500">
                  {card.label}
                </p>
                <p className="mt-1.5 text-3xl font-black text-[#010D47]">
                  {card.value}
                </p>
              </div>
              <div
                className={`flex h-12 w-12 items-center justify-center rounded-2xl shrink-0 ${card.tone}`}
              >
                <Icon className="h-6 w-6" />
              </div>
            </div>
          )
        })}
      </div>

      {/* Registration Progress Bar */}
      <div className="portal-card p-6">
        <div className="flex items-center justify-between text-sm font-bold text-[#010D47] mb-2.5">
          <span>Overall Student Registration Progress</span>
          <span className="text-[#FF6600]">
            {stats.total_registered_students} / {stats.total_students} ({progressPct}%)
          </span>
        </div>
        <div className="h-3 w-full rounded-full bg-[#F5F7FC] border border-slate-200 overflow-hidden">
          <div
            className="h-full rounded-full bg-[#010D47] transition-all"
            style={{ width: `${progressPct}%` }}
          />
        </div>
      </div>

      {/* Independent Server Controls: Team Selection Server & Faculty Selection Server */}
      {(() => {
        const teamStatus = (
          serverStatus?.team_selection_status ||
          serverStatus?.portal_status ||
          stats.team_selection_status ||
          stats.portal_status ||
          'RUNNING'
        ).toUpperCase()
        const facultyStatus = (
          serverStatus?.faculty_selection_status ||
          stats.faculty_selection_status ||
          'RUNNING'
        ).toUpperCase()

        const serverCards = [
          {
            key: 'team_selection',
            title: 'Team Selection Server',
            description:
              'Controls Student Portal login, team formation, and team registration/modification APIs.',
            status: teamStatus,
            lastStarted: serverStatus?.last_started_at,
            lastStopped: serverStatus?.last_stopped_at,
          },
          {
            key: 'faculty_selection',
            title: 'Faculty Selection Server',
            description:
              'Controls Faculty Selection, team allocation, and editable faculty team count operations.',
            status: facultyStatus,
            lastStarted: serverStatus?.faculty_last_started_at,
            lastStopped: serverStatus?.faculty_last_stopped_at,
          },
        ]

        return (
          <div className="space-y-3">
            {serverFeedback && (
              <AlertBanner type={serverFeedback.ok ? 'success' : 'error'}>
                {serverFeedback.message}
              </AlertBanner>
            )}
            <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
              {serverCards.map((srv) => {
                const isRunning = srv.status === 'RUNNING'
                const isStopped = srv.status === 'STOPPED'
                const isBusy = serverActionKey.startsWith(`${srv.key}:`)
                return (
                  <div key={srv.key} className="portal-card p-5 space-y-4">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="flex items-start gap-3">
                        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-[#010D47] text-[#00FFFF]">
                          <Server className="h-5 w-5" />
                        </div>
                        <div>
                          <div className="flex flex-wrap items-center gap-2">
                            <h2 className="text-base font-bold text-[#010D47]">
                              {srv.title}
                            </h2>
                            <span
                              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-extrabold ${
                                isRunning
                                  ? 'bg-emerald-100 text-emerald-800 border-emerald-200'
                                  : 'bg-red-100 text-red-800 border-red-200'
                              }`}
                            >
                              <span
                                className={`h-2 w-2 rounded-full ${
                                  isRunning ? 'bg-emerald-600' : 'bg-red-600'
                                }`}
                              />
                              {isRunning ? 'Running' : 'Stopped'}
                            </span>
                          </div>
                          <p className="mt-1 text-xs text-slate-500">
                            {srv.description}
                          </p>
                        </div>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-3">
                      <div className="text-[11px] text-slate-500 space-y-0.5">
                        <p>
                          Last Started:{' '}
                          <strong className="text-[#010D47]">
                            {srv.lastStarted
                              ? new Date(srv.lastStarted).toLocaleString()
                              : 'Not recorded'}
                          </strong>
                        </p>
                        <p>
                          Last Stopped:{' '}
                          <strong className="text-[#010D47]">
                            {srv.lastStopped
                              ? new Date(srv.lastStopped).toLocaleString()
                              : 'Not recorded'}
                          </strong>
                        </p>
                      </div>

                      <div className="flex flex-wrap items-center gap-2.5">
                        <button
                          type="button"
                          disabled={Boolean(serverActionKey) || isRunning}
                          onClick={() => handleStartServerTarget(srv.key)}
                          className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-xs sm:text-sm font-bold text-white shadow-xs hover:bg-emerald-700 disabled:bg-slate-200 disabled:text-slate-500 disabled:cursor-not-allowed transition cursor-pointer"
                        >
                          {isBusy && serverActionKey.endsWith(':start') ? (
                            <Loader2 className="h-4 w-4 animate-spin" />
                          ) : (
                            <Play className="h-4 w-4" />
                          )}
                          Start Server
                        </button>
                        <button
                          type="button"
                          disabled={Boolean(serverActionKey) || isStopped}
                          onClick={() => setConfirmStopTarget(srv.key)}
                          className="inline-flex items-center gap-1.5 rounded-xl bg-red-600 px-4 py-2 text-xs sm:text-sm font-bold text-white shadow-xs hover:bg-red-700 disabled:bg-slate-200 disabled:text-slate-500 disabled:cursor-not-allowed transition cursor-pointer"
                        >
                          {isBusy && serverActionKey.endsWith(':stop') ? (
                            <Loader2 className="h-4 w-4 animate-spin" />
                          ) : (
                            <Square className="h-4 w-4" />
                          )}
                          Stop Server
                        </button>
                      </div>
                    </div>
                  </div>
                )
              })}
            </div>
          </div>
        )
      })()}

      {/* Confirmation Email Delivery & Gmail SMTP Test */}
      <div className="portal-card p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-[#010D47] text-[#00FFFF]">
              <Mail className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-[#010D47]">
                Confirmation Email Delivery (Gmail SMTP)
              </h2>
              <p className="text-xs text-slate-500">
                Admin-triggered individual emails per recipient (no CC/BCC) via configured Gmail SMTP. Already-sent recipients are skipped automatically.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <div className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-[#F5F7FC] px-4 py-2 text-sm font-bold">
              <span className="text-emerald-700">
                {stats.email_sent_count} Successful
              </span>
              <span className="text-slate-300">|</span>
              <span className={stats.email_failed_count > 0 ? 'text-[#FF6600]' : 'text-slate-600'}>
                {stats.email_failed_count} Failed
              </span>
              {stats.email_pending_count > 0 && (
                <>
                  <span className="text-slate-300">|</span>
                  <span className="text-amber-700">
                    {stats.email_pending_count} Pending
                  </span>
                </>
              )}
            </div>

            <button
              type="button"
              disabled={sendingAllEmails || stats.total_teams === 0}
              onClick={() => setConfirmSendAllOpen(true)}
              className="btn-secondary py-2 px-4 text-xs sm:text-sm disabled:opacity-50"
            >
              <Send className="h-3.5 w-3.5 text-[#00FFFF]" />
              {sendingAllEmails ? 'Sending All...' : 'Send Emails to All Teams'}
            </button>

            <button
              type="button"
              disabled={
                retryingEmails ||
                (stats.email_failed_count === 0 && stats.email_pending_count === 0)
              }
              onClick={handleRetryFailedEmails}
              className="btn-primary py-2 px-4 text-xs sm:text-sm disabled:bg-slate-200 disabled:text-slate-500"
            >
              <RefreshCw className="h-4 w-4" />
              {retryingEmails ? 'Retrying...' : 'Retry Failed Emails'}
            </button>
          </div>
        </div>

        <form
          onSubmit={handleTestSmtp}
          className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3 rounded-xl border border-slate-200 bg-[#F5F7FC] p-3.5"
        >
          <input
            type="email"
            value={testEmailAddress}
            onChange={(e) => setTestEmailAddress(e.target.value)}
            placeholder="Optional: enter test recipient email to verify delivery..."
            className="flex-1 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs sm:text-sm text-[#010D47] focus:border-[#010D47] focus:outline-none"
          />
          <button
            type="submit"
            disabled={testingSmtp}
            className="btn-secondary py-2 px-4 text-xs sm:text-sm shrink-0"
          >
            <Send className="h-3.5 w-3.5 text-[#00FFFF]" />
            {testingSmtp
              ? 'Testing SMTP...'
              : testEmailAddress.trim()
              ? 'Send Test Email'
              : 'Test SMTP Connection'}
          </button>
        </form>

        {smtpFeedback && (
          <AlertBanner type={smtpFeedback.ok ? 'success' : 'error'}>
            {smtpFeedback.message}
          </AlertBanner>
        )}

        {retryFeedback && (
          <AlertBanner type={stats.email_failed_count > 0 ? 'warning' : 'success'}>
            {retryFeedback}
          </AlertBanner>
        )}
      </div>

      {/* Faculty Management & Allocation Overview */}
      <div className="portal-card p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-[#010D47] text-[#00FFFF]">
              <GraduationCap className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-[#010D47]">
                Faculty Management &amp; Team Allocation
              </h2>
              <p className="text-xs text-slate-500">
                Live faculty workload, 2P/3P/4P team allocation counts, and unallocated teams.
              </p>
            </div>
          </div>
          <Link to="/admin/faculty" className="btn-secondary py-2 px-4 text-xs sm:text-sm">
            <Layers className="h-4 w-4 text-[#00FFFF]" />
            Open Faculty Management
          </Link>
        </div>

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {[
            { label: 'Total Faculty Records', val: stats.total_faculty ?? facultyOverview?.total_faculty ?? 0 },
            { label: 'Active Faculty', val: stats.active_faculty ?? facultyOverview?.active_faculty ?? 0 },
            { label: 'Total Allocated Teams', val: stats.total_allocated_teams ?? facultyOverview?.total_allocated_teams ?? 0 },
            { label: 'Unallocated Teams', val: stats.unallocated_teams ?? facultyOverview?.unallocated_teams ?? 0 },
            { label: 'Total 2P Teams', val: stats.two_member_teams ?? 0 },
            { label: 'Total 3P Teams', val: stats.three_member_teams ?? 0 },
            { label: 'Total 4P Teams', val: stats.four_member_teams ?? 0 },
            { label: 'Students Under Faculty', val: stats.total_students_under_faculty ?? facultyOverview?.total_students_under_faculty ?? 0 },
          ].map((item) => (
            <div key={item.label} className="rounded-2xl border border-slate-200 bg-[#F5F7FC] p-3.5">
              <p className="text-[11px] font-bold uppercase tracking-wide text-slate-500">{item.label}</p>
              <p className="mt-1 text-2xl font-black text-[#010D47]">{item.val}</p>
            </div>
          ))}
        </div>

        {facultyOverview && (
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2 pt-2">
            {/* Faculty Workload Chart */}
            <div className="rounded-2xl border border-slate-200 p-4 space-y-3">
              <h3 className="text-sm font-bold text-[#010D47]">
                Faculty-wise Team Allocation &amp; Workload Comparison
              </h3>
              {facultyOverview.faculty_workload.filter((f) => f.total_teams > 0).length === 0 ? (
                <p className="text-xs text-slate-500 py-4">
                  No teams allocated to faculty members yet.
                </p>
              ) : (
                <div className="space-y-2 max-h-48 overflow-y-auto pr-1">
                  {(() => {
                    const topList = facultyOverview.faculty_workload
                      .filter((f) => f.total_teams > 0)
                      .slice(0, 10)
                    const maxT = Math.max(1, ...topList.map((x) => x.total_teams))
                    return topList.map((f) => (
                      <div key={f.id} className="space-y-1">
                        <div className="flex justify-between text-xs">
                          <Link to={`/admin/faculty/${f.id}`} className="font-bold text-[#010D47] hover:text-[#FF6600] truncate max-w-[60%]">
                            {f.name}
                          </Link>
                          <span className="font-semibold text-slate-600">
                            {f.total_teams} teams ({f.total_students} students)
                          </span>
                        </div>
                        <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
                          <div
                            className="h-full rounded-full bg-[#010D47]"
                            style={{ width: `${Math.round((f.total_teams / maxT) * 100)}%` }}
                          />
                        </div>
                      </div>
                    ))
                  })()}
                </div>
              )}
            </div>

            {/* 2P/3P/4P Distribution & Faculty Without Assigned Teams */}
            <div className="rounded-2xl border border-slate-200 p-4 space-y-3">
              <h3 className="text-sm font-bold text-[#010D47]">
                2P vs 3P vs 4P Team Distribution ({facultyOverview.faculty_without_teams.length} Faculty Without Teams)
              </h3>
              {(() => {
                const denom = Math.max(1, stats.total_teams || 0)
                return (
                  <div className="space-y-2.5">
                    {[
                      { label: '2P Teams', val: stats.two_member_teams, bar: 'bg-[#010D47]' },
                      { label: '3P Teams', val: stats.three_member_teams, bar: 'bg-[#FF6600]' },
                      { label: '4P Teams', val: stats.four_member_teams, bar: 'bg-emerald-600' },
                    ].map((d) => (
                      <div key={d.label} className="space-y-1">
                        <div className="flex justify-between text-xs font-semibold">
                          <span>{d.label}</span>
                          <span>{d.val}</span>
                        </div>
                        <div className="h-2.5 rounded-full bg-slate-100 overflow-hidden">
                          <div
                            className={`h-full rounded-full ${d.bar}`}
                            style={{ width: `${Math.round((d.val / denom) * 100)}%` }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                )
              })()}
            </div>
          </div>
        )}
      </div>

      {/* Quick Navigation */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <Link
          to="/admin/faculty"
          className="portal-card p-5 hover:border-[#010D47] hover:shadow-md transition"
        >
          <h2 className="text-base font-bold text-[#010D47]">
            Faculty Management →
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            Manage faculty master list, assign 2P/3P/4P teams, and export PDF/Excel reports.
          </p>
        </Link>
        <Link
          to="/admin/students"
          className="portal-card p-5 hover:border-[#010D47] hover:shadow-md transition"
        >
          <h2 className="text-base font-bold text-[#010D47]">
            Student Management →
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            Search students by Registration Number or Name, and filter by Section (A1–A6).
          </p>
        </Link>
        <Link
          to="/admin/teams"
          className="portal-card p-5 hover:border-[#010D47] hover:shadow-md transition"
        >
          <h2 className="text-base font-bold text-[#010D47]">
            Team Management →
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            Filter registered teams by team size (2–4) or section (A1–A6) and inspect full member details.
          </p>
        </Link>
        <Link
          to="/admin/reports"
          className="portal-card p-5 hover:border-[#010D47] hover:shadow-md transition"
        >
          <h2 className="text-base font-bold text-[#010D47]">
            Excel Reports →
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            Download the 7 separate Excel workbooks or all together as a ZIP archive.
          </p>
        </Link>
        <Link
          to="/admin/server"
          className="portal-card p-5 hover:border-[#010D47] hover:shadow-md transition"
        >
          <h2 className="text-base font-bold text-[#010D47] flex items-center gap-1.5">
            <Server className="h-4 w-4 text-[#FF6600]" />
            Server Management →
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            Inspect Railway application health, audit history, and authorized start/stop controls.
          </p>
        </Link>
      </div>
      <ConfirmDialog
        open={confirmSendAllOpen}
        title="Send Confirmation Emails to All Registered Teams?"
        message={`This will send separate confirmation emails ("Assignment Team Members") via Gmail SMTP to every pending or failed team member across all ${stats.total_teams} registered team(s). Already-sent recipients will be skipped automatically.`}
        confirmText={sendingAllEmails ? 'Sending...' : 'Yes, Send Confirmation Emails'}
        onConfirm={handleSendAllTeams}
        onCancel={() => {
          if (!sendingAllEmails) setConfirmSendAllOpen(false)
        }}
        loading={sendingAllEmails}
      />
      <ConfirmDialog
        open={Boolean(confirmStopTarget)}
        title={
          confirmStopTarget === 'faculty_selection'
            ? 'Confirm Stopping Faculty Selection Server?'
            : 'Confirm Stopping Team Selection Server?'
        }
        message={
          confirmStopTarget === 'faculty_selection'
            ? 'Are you sure you want to stop the Faculty Selection Server? Faculty selection and team allocation operations will be disabled until restarted.'
            : 'Are you sure you want to stop the Team Selection Server? Students will no longer be able to log in or register/modify teams.'
        }
        confirmText={
          serverActionKey.endsWith(':stop') ? 'Stopping...' : 'Yes, Stop Server'
        }
        onConfirm={handleConfirmedStopTarget}
        onCancel={() => {
          if (!serverActionKey) setConfirmStopTarget(null)
        }}
        loading={serverActionKey.endsWith(':stop')}
      />
    </div>
  )
}
