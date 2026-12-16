import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  FileSpreadsheet,
  Mail,
  RefreshCw,
  Send,
  Server,
  ShieldCheck,
  Upload,
  UserCheck,
  UserMinus,
  Users,
} from 'lucide-react'
import { ALL_SECTIONS } from '../../services/validation'
import { api } from '../../services/api'
import { AdminDashboardSkeleton } from '../../components/Skeletons'
import AlertBanner from '../../components/AlertBanner'
import ConfirmDialog from '../../components/ConfirmDialog'

export default function AdminDashboardPage() {
  const [stats, setStats] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [retryingEmails, setRetryingEmails] = useState(false)
  const [sendingAllEmails, setSendingAllEmails] = useState(false)
  const [confirmSendAllOpen, setConfirmSendAllOpen] = useState(false)
  const [retryFeedback, setRetryFeedback] = useState('')
  const [testEmailAddress, setTestEmailAddress] = useState('')
  const [testingSmtp, setTestingSmtp] = useState(false)
  const [smtpFeedback, setSmtpFeedback] = useState(null)

  const loadStats = useCallback(() => {
    setLoading(true)
    api
      .getAdminStats()
      .then(setStats)
      .catch((err) => setError(err.message || 'Failed to load dashboard statistics.'))
      .finally(() => setLoading(false))
  }, [])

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
    setTestingSmtp(true)
    setSmtpFeedback(null)
    try {
      const trimmed = testEmailAddress.trim()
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

  const teamSizeCards = [
    { label: '2-Member Teams', value: stats.two_member_teams },
    { label: '3-Member Teams', value: stats.three_member_teams },
    { label: '4-Member Teams', value: stats.four_member_teams },
  ]

  const sectionCounts = stats.section_breakdown || {}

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

        <div className="flex flex-wrap gap-2.5">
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

      {/* Team Sizes & Section Distribution (A1-A6, No Group A/B) */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="portal-card p-5 lg:col-span-5 space-y-3">
          <h2 className="text-sm font-bold uppercase tracking-wide text-[#010D47]">
            Teams by Size
          </h2>
          <div className="grid grid-cols-3 gap-3">
            {teamSizeCards.map((tc) => (
              <div
                key={tc.label}
                className="rounded-xl border border-slate-200 bg-[#F5F7FC] p-3 text-center"
              >
                <p className="text-[11px] font-bold uppercase text-slate-500">
                  {tc.label}
                </p>
                <p className="mt-1 text-2xl font-black text-[#010D47]">
                  {tc.value}
                </p>
              </div>
            ))}
          </div>
        </div>

        <div className="portal-card p-5 lg:col-span-7 space-y-3">
          <h2 className="text-sm font-bold uppercase tracking-wide text-[#010D47]">
            Student Distribution Across Sections (A1–A6)
          </h2>
          <div className="grid grid-cols-3 gap-2.5 sm:grid-cols-6">
            {ALL_SECTIONS.map((sec) => (
              <div
                key={sec}
                className="rounded-xl border border-slate-200 bg-[#F5F7FC] p-3 text-center"
              >
                <p className="text-xs font-bold text-[#010D47]">{sec}</p>
                <p className="mt-1 text-xl font-black text-[#010D47]">
                  {sectionCounts[sec] ?? 0}
                </p>
              </div>
            ))}
          </div>
        </div>
      </div>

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

      {/* Quick Navigation */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Link
          to="/admin/students"
          className="portal-card p-5 hover:border-[#010D47] hover:shadow-md transition"
        >
          <h2 className="text-base font-bold text-[#010D47]">
            Student Management →
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            Search students by Batch Number, Registration Number, or Name, and filter by Section (A1–A6).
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
    </div>
  )
}
