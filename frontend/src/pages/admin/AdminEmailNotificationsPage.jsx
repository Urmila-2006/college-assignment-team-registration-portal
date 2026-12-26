import { useCallback, useEffect, useState } from 'react'
import {
  Activity,
  CheckCircle2,
  Clock,
  Eye,
  Mail,
  RefreshCw,
  Search,
  Send,
  Settings,
  ShieldCheck,
  X,
  XCircle,
} from 'lucide-react'
import { api } from '../../services/api'
import AlertBanner from '../../components/AlertBanner'
import ConfirmDialog from '../../components/ConfirmDialog'
import { TableSkeleton } from '../../components/Skeletons'

const STATUS_TABS = [
  { key: '', label: 'All' },
  { key: 'ACCEPTED', label: 'Accepted' },
  { key: 'DELIVERED', label: 'Delivered' },
  { key: 'SENT', label: 'Sent' },
  { key: 'FAILED', label: 'Failed' },
  { key: 'PENDING', label: 'Pending' },
]

export default function AdminEmailNotificationsPage() {
  const [overview, setOverview] = useState(null)
  const [configStatus, setConfigStatus] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const [statusFilter, setStatusFilter] = useState('')
  const [search, setSearch] = useState('')
  const [debouncedSearch, setDebouncedSearch] = useState('')
  const [page, setPage] = useState(1)

  const [retryingAll, setRetryingAll] = useState(false)
  const [sendingAll, setSendingAll] = useState(false)
  const [confirmSendAllOpen, setConfirmSendAllOpen] = useState(false)
  const [batchLimit, setBatchLimit] = useState('')
  const [resendingId, setResendingId] = useState(null)
  const [detailLog, setDetailLog] = useState(null)
  const [domainVerifiedOverride, setDomainVerifiedOverride] = useState(false)

  // Resend Settings & Test Modal state
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [savingSettings, setSavingSettings] = useState(false)
  const [verifyingConfig, setVerifyingConfig] = useState(false)
  const [sendingTest, setSendingTest] = useState(false)
  const [modalFeedback, setModalFeedback] = useState(null)
  const [testRecipient, setTestRecipient] = useState('')
  const [form, setForm] = useState({
    sender_email: '',
    sender_name: 'Assignment Team Registration Portal',
    reply_to_email: '',
    resend_api_key: '',
  })

  // Webhook Events Modal state
  const [webhooksOpen, setWebhooksOpen] = useState(false)
  const [loadingWebhooks, setLoadingWebhooks] = useState(false)
  const [webhookEvents, setWebhookEvents] = useState([])

  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedSearch(search)
      setPage(1)
    }, 250)
    return () => clearTimeout(t)
  }, [search])

  const loadData = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [ov, cfg] = await Promise.all([
        api.getAdminEmails({
          status: statusFilter,
          search: debouncedSearch.trim(),
          page,
          page_size: 25,
        }),
        api.getAdminEmailConfig(),
      ])
      setOverview(ov)
      setConfigStatus(cfg)
    } catch (err) {
      setError(err.message || 'Failed to load email notifications.')
    } finally {
      setLoading(false)
    }
  }, [statusFilter, debouncedSearch, page])

  useEffect(() => {
    loadData()
  }, [loadData])

  const openSettingsModal = () => {
    setModalFeedback(null)
    setForm({
      sender_email: configStatus?.sender_email || '',
      sender_name:
        configStatus?.sender_name || 'Assignment Team Registration Portal',
      reply_to_email: configStatus?.reply_to_email || '',
      resend_api_key: '',
    })
    setSettingsOpen(true)
  }

  const handleSaveSettings = async (e) => {
    e.preventDefault()
    setSavingSettings(true)
    setModalFeedback(null)
    try {
      const payload = {
        sender_email: form.sender_email.trim() || null,
        sender_name:
          form.sender_name.trim() || 'Assignment Team Registration Portal',
        reply_to_email: form.reply_to_email.trim() || null,
        resend_api_key: form.resend_api_key.trim() || null,
      }
      const updated = await api.saveAdminEmailConfig(payload)
      setConfigStatus(updated)
      setDomainVerifiedOverride(false)
      setForm((prev) => ({ ...prev, resend_api_key: '' }))
      setModalFeedback({
        ok: true,
        message: 'Resend settings saved securely to PostgreSQL.',
      })
      loadData()
    } catch (err) {
      setModalFeedback({
        ok: false,
        message: err.message || 'Failed to save Resend settings.',
      })
    } finally {
      setSavingSettings(false)
    }
  }

  const handleVerifyConfiguration = async () => {
    setVerifyingConfig(true)
    setError('')
    setNotice('')
    setModalFeedback(null)
    try {
      const res = await api.verifyAdminResendConfig()
      if (res.ok) {
        setDomainVerifiedOverride(true)
      } else {
        setDomainVerifiedOverride(false)
      }
      if (settingsOpen) {
        setModalFeedback({ ok: res.ok, message: res.message })
      } else if (res.ok) {
        setNotice(res.message)
      } else {
        setError(res.message)
      }
      loadData()
    } catch (err) {
      setDomainVerifiedOverride(false)
      const msg = err.message || 'Configuration verification failed.'
      if (settingsOpen) {
        setModalFeedback({ ok: false, message: msg })
      } else {
        setError(msg)
      }
    } finally {
      setVerifyingConfig(false)
    }
  }

  const handleSendTestEmail = async () => {
    const target = testRecipient.trim() || configStatus?.sender_email || ''
    if (!target) {
      setModalFeedback({
        ok: false,
        message: 'Enter a recipient email address to send a test email.',
      })
      return
    }
    setSendingTest(true)
    setModalFeedback(null)
    try {
      const res = await api.testAdminResendEmail(target)
      setModalFeedback({ ok: res.ok, message: res.message })
    } catch (err) {
      setModalFeedback({
        ok: false,
        message: err.message || 'Failed to send test email.',
      })
    } finally {
      setSendingTest(false)
    }
  }

  const handleOpenWebhooks = async () => {
    setWebhooksOpen(true)
    setLoadingWebhooks(true)
    try {
      const events = await api.getAdminEmailWebhooks(50)
      setWebhookEvents(Array.isArray(events) ? events : [])
    } catch (err) {
      setError(err.message || 'Failed to load webhook events.')
    } finally {
      setLoadingWebhooks(false)
    }
  }

  const handleResendRow = async (logId) => {
    setResendingId(logId)
    setError('')
    setNotice('')
    try {
      const updated = await api.resendSingleEmail(logId)
      if (
        updated.status === 'SENT' ||
        updated.status === 'ACCEPTED' ||
        updated.status === 'DELIVERED'
      ) {
        setNotice(`Email submitted to ${updated.recipient_email} via Resend.`)
      } else {
        setError(
          updated.error_message ||
            `Resend failed for ${updated.recipient_email}.`
        )
      }
      loadData()
    } catch (err) {
      setError(err.message || 'Failed to resend email.')
    } finally {
      setResendingId(null)
    }
  }

  const handleRetryAllFailed = async () => {
    setRetryingAll(true)
    setError('')
    setNotice('')
    try {
      const res = await api.retryFailedEmails()
      setNotice(
        `Retried ${res.teams_processed} team(s): ${res.sent_now} sent, ${res.failed_now} failed.`
      )
      loadData()
    } catch (err) {
      setError(err.message || 'Failed to retry failed emails.')
    } finally {
      setRetryingAll(false)
    }
  }

  const handleConfirmSendAll = async () => {
    if (sendingAll) return
    setSendingAll(true)
    setError('')
    setNotice('')
    try {
      const parsedLimit = batchLimit ? Number(batchLimit) : null
      const res = await api.sendAllTeamEmails(parsedLimit)
      setConfirmSendAllOpen(false)
      if (res.sent_now === 0 && res.failed_now > 0) {
        setError(
          `Bulk send completed with failures across ${res.teams_processed} team(s): 0 accepted, ${res.failed_now} failed.`
        )
      } else {
        setNotice(
          `Processed ${res.teams_processed} team(s): ${res.sent_now} accepted by Resend, ${res.failed_now} failed (${res.skipped_already_sent} already sent skipped).`
        )
      }
      loadData()
    } catch (err) {
      setConfirmSendAllOpen(false)
      setError(err.message || 'Failed to send notifications.')
      loadData()
    } finally {
      setSendingAll(false)
    }
  }

  const logs = overview?.logs || []
  const rawDomainWarning =
    configStatus?.domain_verification_warning ||
    overview?.domain_verification_warning ||
    ''
  const domainWarning = domainVerifiedOverride ? '' : rawDomainWarning
  const domainBlocked = Boolean(domainWarning)

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-[#010D47]">
            Email Notifications
          </h1>
          <p className="text-sm text-slate-500">
            Resend HTTPS API email delivery and real-time Resend webhook delivery tracking.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={openSettingsModal}
            className="btn-secondary py-2.5 px-4 text-xs sm:text-sm"
          >
            <Settings className="h-4 w-4 text-[#00FFFF]" />
            Configure Resend
          </button>
          <button
            type="button"
            disabled={verifyingConfig}
            onClick={handleVerifyConfiguration}
            className="btn-outline py-2.5 px-4 text-xs sm:text-sm"
          >
            <ShieldCheck className="h-4 w-4 text-[#010D47]" />
            {verifyingConfig ? 'Verifying...' : 'Verify Configuration'}
          </button>
          <button
            type="button"
            onClick={handleOpenWebhooks}
            className="btn-outline py-2.5 px-4 text-xs sm:text-sm"
          >
            <Activity className="h-4 w-4 text-[#010D47]" />
            View Webhook Events
          </button>
          <button
            type="button"
            disabled={
              sendingAll ||
              domainBlocked ||
              (overview?.eligible_students_count || 0) === 0
            }
            onClick={() => setConfirmSendAllOpen(true)}
            title={domainBlocked ? domainWarning : undefined}
            className="btn-secondary py-2.5 px-4 text-xs sm:text-sm disabled:opacity-50"
          >
            <Send className="h-4 w-4 text-[#00FFFF]" />
            {sendingAll ? 'Sending...' : 'Send to All Registered Students'}
          </button>
          <button
            type="button"
            disabled={
              retryingAll ||
              domainBlocked ||
              ((overview?.failed_count || 0) === 0 &&
                (overview?.pending_count || 0) === 0)
            }
            onClick={handleRetryAllFailed}
            title={domainBlocked ? domainWarning : undefined}
            className="btn-primary py-2.5 px-4 text-xs sm:text-sm disabled:opacity-50"
          >
            <RefreshCw className={`h-4 w-4 ${retryingAll ? 'animate-spin' : ''}`} />
            {retryingAll ? 'Retrying...' : 'Retry All Failed'}
          </button>
        </div>
      </div>

      {domainWarning && (
        <AlertBanner type="error">
          <strong>Sending Domain Verification Required:</strong>{' '}
          Your sending domain is not verified in Resend. Verify the domain and its DNS records before sending emails. Click <strong>Verify Configuration</strong> after verifying your domain in Resend to re-enable retries.
        </AlertBanner>
      )}
      {notice && <AlertBanner type="success">{notice}</AlertBanner>}
      {error && <AlertBanner type="error">{error}</AlertBanner>}

      {/* A. Resend Settings & Delivery Summary Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="portal-card p-4 space-y-1.5">
          <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
            Resend API Status
          </span>
          <div className="flex items-center justify-between">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-extrabold ${
                configStatus?.resend_status === 'CONFIGURED'
                  ? 'bg-emerald-100 text-emerald-800'
                  : 'bg-amber-100 text-amber-800'
              }`}
            >
              {configStatus?.resend_status || 'UNCONFIGURED'}
            </span>
            <ShieldCheck className="h-4 w-4 text-[#010D47]" />
          </div>
          <p className="text-[11px] text-slate-500 truncate">
            Sender: <strong>{configStatus?.sender_email || 'Not configured'}</strong>
          </p>
          <p className="text-[11px] text-slate-500 truncate">
            Reply-To: <strong>{configStatus?.reply_to_email || 'Not set'}</strong>
          </p>
        </div>

        <div className="portal-card p-4 space-y-1.5">
          <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
            Webhook &amp; Last API Request
          </span>
          <div className="flex items-center justify-between">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-extrabold ${
                configStatus?.has_webhook_secret
                  ? 'bg-emerald-100 text-emerald-800'
                  : 'bg-slate-100 text-slate-600'
              }`}
            >
              {configStatus?.has_webhook_secret ? 'WEBHOOK ACTIVE' : 'NO WEBHOOK SECRET'}
            </span>
            <Clock className="h-4 w-4 text-emerald-600 shrink-0" />
          </div>
          <p className="text-[11px] text-slate-500">
            Last Success:{' '}
            <strong className="text-[#010D47]">
              {overview?.last_successful_at
                ? new Date(overview.last_successful_at).toLocaleString()
                : 'Not yet recorded'}
            </strong>
          </p>
          <p className="text-[11px] text-slate-500">
            Source: <strong>{configStatus?.source || 'environment'}</strong>
          </p>
        </div>

        <div className="portal-card p-4 space-y-1.5">
          <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
            Submitted / Delivered
          </span>
          <div className="flex items-baseline gap-2.5">
            <span className="text-2xl font-black text-[#010D47]">
              {overview?.total_emails ?? 0}
            </span>
            <span className="text-xs font-semibold text-slate-400">/</span>
            <span className="text-2xl font-black text-emerald-700">
              {overview?.delivered_count ?? 0}
            </span>
          </div>
          <p className="text-[11px] text-slate-500">
            Accepted: <strong>{overview?.accepted_count ?? 0}</strong> • Eligible Students:{' '}
            <strong>{overview?.eligible_students_count ?? 0}</strong>
          </p>
        </div>

        <div className="portal-card p-4 space-y-1.5">
          <span className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
            Failed / Bounced / Pending
          </span>
          <div className="flex items-baseline gap-2.5">
            <span className="text-2xl font-black text-red-600">
              {overview?.failed_count ?? 0}
            </span>
            <span className="text-xs font-semibold text-slate-400">/</span>
            <span className="text-2xl font-black text-amber-700">
              {overview?.bounced_count ?? 0}
            </span>
            <span className="text-xs font-semibold text-slate-400">/</span>
            <span className="text-2xl font-black text-slate-600">
              {overview?.pending_count ?? 0}
            </span>
          </div>
          <div className="pt-0.5 flex items-center gap-2">
            <button
              type="button"
              onClick={openSettingsModal}
              className="text-[11px] font-bold text-[#010D47] underline hover:text-[#FF6600] cursor-pointer"
            >
              Send Test Email →
            </button>
          </div>
        </div>
      </div>

      {/* B. Email Delivery Logs */}
      <div className="portal-card p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-1.5">
            {STATUS_TABS.map((tab) => {
              const active = statusFilter === tab.key
              return (
                <button
                  key={tab.key || 'all'}
                  type="button"
                  onClick={() => {
                    setStatusFilter(tab.key)
                    setPage(1)
                  }}
                  className={`rounded-xl px-3.5 py-1.5 text-xs font-bold transition cursor-pointer ${
                    active
                      ? 'bg-[#010D47] text-[#00FFFF]'
                      : 'bg-[#F5F7FC] text-slate-700 hover:bg-slate-200'
                  }`}
                >
                  {tab.label}
                </button>
              )
            })}
          </div>

          <div className="flex flex-wrap items-center gap-2.5 w-full sm:w-auto">
            <select
              value={batchLimit}
              onChange={(e) => setBatchLimit(e.target.value)}
              className="rounded-xl border border-slate-300 px-3 py-1.5 text-xs text-[#010D47] bg-white"
              title="Optional team batch limit for bulk send"
            >
              <option value="">Bulk Send: All Teams</option>
              <option value="5">Test Batch: First 5 Teams</option>
              <option value="20">Batch: First 20 Teams</option>
            </select>

            <div className="relative flex-1 sm:w-72">
              <Search className="h-4 w-4 text-slate-400 absolute left-3 top-2.5" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search recipient, subject, or status..."
                className="w-full rounded-xl border border-slate-300 pl-9 pr-3 py-1.5 text-xs sm:text-sm text-[#010D47] focus:border-[#010D47] focus:outline-none"
              />
            </div>
          </div>
        </div>

        {loading ? (
          <TableSkeleton rows={6} cols={8} />
        ) : logs.length === 0 ? (
          <div className="py-12 text-center text-sm text-slate-500">
            No email delivery logs match the current filter.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs sm:text-sm">
              <thead className="border-b border-slate-200 bg-[#F5F7FC] text-[11px] font-bold uppercase text-slate-600">
                <tr>
                  <th className="px-3 py-2.5">Team</th>
                  <th className="px-3 py-2.5">Recipient</th>
                  <th className="px-3 py-2.5">Email Address</th>
                  <th className="px-3 py-2.5">Provider</th>
                  <th className="px-3 py-2.5">Status</th>
                  <th className="px-3 py-2.5">Attempts</th>
                  <th className="px-3 py-2.5">Timestamp</th>
                  <th className="px-3 py-2.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {logs.map((log) => (
                  <tr key={log.id} className="hover:bg-slate-50/70">
                    <td className="px-3 py-2.5 font-mono font-bold text-[#010D47]">
                      {log.team_number || `#${log.team_id}`}
                    </td>
                    <td className="px-3 py-2.5 font-semibold text-[#010D47]">
                      {log.recipient_name}
                    </td>
                    <td className="px-3 py-2.5 font-mono text-xs text-slate-600">
                      {log.recipient_email}
                    </td>
                    <td className="px-3 py-2.5 text-xs">
                      <span className="rounded-lg bg-slate-100 px-2 py-0.5 font-semibold text-slate-700">
                        {log.provider_used || 'RESEND'}
                      </span>
                    </td>
                    <td className="px-3 py-2.5">
                      {log.status === 'DELIVERED' || log.status === 'SENT' ? (
                        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-bold text-emerald-800">
                          <CheckCircle2 className="h-3 w-3" />
                          {log.status}
                        </span>
                      ) : log.status === 'ACCEPTED' ? (
                        <span className="inline-flex items-center gap-1 rounded-full bg-sky-100 px-2.5 py-0.5 text-[11px] font-bold text-sky-800">
                          <CheckCircle2 className="h-3 w-3" />
                          ACCEPTED
                        </span>
                      ) : log.status === 'FAILED' ? (
                        <span className="inline-flex items-center gap-1 rounded-full bg-red-100 px-2.5 py-0.5 text-[11px] font-bold text-red-800">
                          <XCircle className="h-3 w-3" />
                          FAILED
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-0.5 text-[11px] font-bold text-amber-800">
                          <Clock className="h-3 w-3" />
                          {log.status}
                        </span>
                      )}
                    </td>
                    <td className="px-3 py-2.5 font-semibold text-slate-700">
                      {log.attempts}
                    </td>
                    <td className="px-3 py-2.5 text-xs text-slate-500">
                      {log.delivered_at
                        ? new Date(log.delivered_at).toLocaleString()
                        : log.sent_at
                        ? new Date(log.sent_at).toLocaleString()
                        : new Date(log.updated_at).toLocaleString()}
                    </td>
                    <td className="px-3 py-2.5 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => setDetailLog(log)}
                          className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-[#010D47] hover:bg-slate-100 cursor-pointer"
                        >
                          <Eye className="h-3.5 w-3.5 inline mr-1" />
                          Details
                        </button>
                        <button
                          type="button"
                          disabled={resendingId === log.id || domainBlocked}
                          title={domainBlocked ? domainWarning : undefined}
                          onClick={() => handleResendRow(log.id)}
                          className="rounded-lg bg-[#010D47] px-2.5 py-1 text-xs font-semibold text-[#00FFFF] hover:bg-[#010D47]/90 disabled:opacity-50 cursor-pointer"
                        >
                          {resendingId === log.id ? 'Sending...' : 'Resend'}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {overview && overview.total > 0 && (
          <div className="flex flex-wrap items-center justify-between gap-3 pt-1 text-xs sm:text-sm">
            <span className="text-slate-600">
              Page <strong className="text-[#010D47]">{overview.page}</strong> of{' '}
              <strong className="text-[#010D47]">{overview.total_pages}</strong> ({overview.total} logs)
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="btn-outline py-1 px-3 text-xs disabled:opacity-40"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={page >= (overview.total_pages || 1)}
                onClick={() => setPage((p) => p + 1)}
                className="btn-secondary py-1 px-3 text-xs disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
        )}
      </div>

      {/* C. Configure Resend Settings Modal */}
      {settingsOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-[#010D47]/60 p-4"
          role="dialog"
          aria-modal="true"
        >
          <div className="w-full max-w-xl max-h-[90vh] overflow-y-auto rounded-3xl bg-white shadow-2xl border border-[#00FFFF]/30">
            <div className="flex items-center justify-between bg-[#010D47] px-6 py-4 text-white">
              <div className="flex items-center gap-2.5">
                <Settings className="h-5 w-5 text-[#00FFFF]" />
                <h2 className="text-base sm:text-lg font-bold">
                  Configure Resend Settings
                </h2>
              </div>
              <button
                type="button"
                onClick={() => setSettingsOpen(false)}
                className="rounded-lg p-1 text-slate-300 hover:bg-white/10 hover:text-white cursor-pointer"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleSaveSettings} className="p-6 space-y-4 text-sm">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label className="block text-xs font-bold uppercase text-slate-600 mb-1">
                    Sender Email
                  </label>
                  <input
                    type="email"
                    value={form.sender_email}
                    onChange={(e) => setForm({ ...form, sender_email: e.target.value })}
                    placeholder="notifications@yourdomain.edu"
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-[#010D47]"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold uppercase text-slate-600 mb-1">
                    Sender Name
                  </label>
                  <input
                    type="text"
                    value={form.sender_name}
                    onChange={(e) => setForm({ ...form, sender_name: e.target.value })}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-[#010D47]"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold uppercase text-slate-600 mb-1">
                    Reply-To Email
                  </label>
                  <input
                    type="email"
                    value={form.reply_to_email}
                    onChange={(e) => setForm({ ...form, reply_to_email: e.target.value })}
                    placeholder="support@yourdomain.edu"
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-[#010D47]"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold uppercase text-slate-600 mb-1">
                    Resend API Key{' '}
                    {configStatus?.has_resend_api_key ? '(Configured — leave blank to keep)' : ''}
                  </label>
                  <input
                    type="password"
                    autoComplete="new-password"
                    value={form.resend_api_key}
                    onChange={(e) => setForm({ ...form, resend_api_key: e.target.value })}
                    placeholder={configStatus?.has_resend_api_key ? 're_••••••••••••' : 're_...'}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-[#010D47]"
                  />
                </div>
              </div>

              <div className="rounded-xl border border-slate-200 bg-[#F5F7FC] p-3.5 space-y-2">
                <label className="block text-xs font-bold uppercase text-slate-600">
                  Send Test Email via Resend
                </label>
                <div className="flex flex-col sm:flex-row gap-2">
                  <input
                    type="email"
                    value={testRecipient}
                    onChange={(e) => setTestRecipient(e.target.value)}
                    placeholder="Enter test recipient email..."
                    className="flex-1 rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-[#010D47]"
                  />
                  <button
                    type="button"
                    disabled={sendingTest}
                    onClick={handleSendTestEmail}
                    className="btn-secondary py-2 px-4 text-xs sm:text-sm shrink-0"
                  >
                    <Send className="h-3.5 w-3.5 text-[#00FFFF]" />
                    {sendingTest ? 'Sending...' : 'Send Test Email'}
                  </button>
                </div>
              </div>

              {modalFeedback && (
                <AlertBanner type={modalFeedback.ok ? 'success' : 'error'}>
                  {modalFeedback.message}
                </AlertBanner>
              )}

              <div className="flex flex-wrap items-center justify-end gap-2.5 border-t border-slate-200 pt-4">
                <button
                  type="button"
                  onClick={() => setSettingsOpen(false)}
                  className="btn-outline py-2 px-4 text-xs sm:text-sm"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  disabled={verifyingConfig}
                  onClick={handleVerifyConfiguration}
                  className="btn-secondary py-2 px-4 text-xs sm:text-sm"
                >
                  {verifyingConfig ? 'Verifying...' : 'Verify Configuration'}
                </button>
                <button
                  type="submit"
                  disabled={savingSettings}
                  className="btn-primary py-2 px-5 text-xs sm:text-sm"
                >
                  {savingSettings ? 'Saving...' : 'Save Settings'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* D. Webhook Events Modal */}
      {webhooksOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-[#010D47]/60 p-4"
          role="dialog"
          aria-modal="true"
        >
          <div className="w-full max-w-3xl max-h-[85vh] overflow-y-auto rounded-3xl bg-white shadow-2xl border border-[#00FFFF]/30">
            <div className="flex items-center justify-between bg-[#010D47] px-6 py-4 text-white">
              <div className="flex items-center gap-2.5">
                <Activity className="h-5 w-5 text-[#00FFFF]" />
                <h2 className="text-base sm:text-lg font-bold">
                  Recent Resend Webhook Events
                </h2>
              </div>
              <button
                type="button"
                onClick={() => setWebhooksOpen(false)}
                className="rounded-lg p-1 text-slate-300 hover:bg-white/10 hover:text-white cursor-pointer"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="p-6 space-y-4">
              {loadingWebhooks ? (
                <TableSkeleton rows={4} cols={5} />
              ) : webhookEvents.length === 0 ? (
                <p className="py-8 text-center text-sm text-slate-500">
                  No Resend webhook events have been received yet.
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-slate-200 bg-[#F5F7FC] text-[11px] font-bold uppercase text-slate-600">
                      <tr>
                        <th className="px-3 py-2">Event</th>
                        <th className="px-3 py-2">Recipient</th>
                        <th className="px-3 py-2">Resend ID</th>
                        <th className="px-3 py-2">Status</th>
                        <th className="px-3 py-2">Event Time</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {webhookEvents.map((ev) => (
                        <tr key={ev.id}>
                          <td className="px-3 py-2 font-mono font-bold text-[#010D47]">
                            {ev.last_webhook_event_type}
                          </td>
                          <td className="px-3 py-2">{ev.recipient_email}</td>
                          <td className="px-3 py-2 font-mono text-[11px] text-slate-500">
                            {ev.provider_message_id || '—'}
                          </td>
                          <td className="px-3 py-2 font-bold">{ev.status}</td>
                          <td className="px-3 py-2 text-slate-500">
                            {ev.last_webhook_at
                              ? new Date(ev.last_webhook_at).toLocaleString()
                              : '—'}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              <div className="flex justify-end">
                <button
                  type="button"
                  onClick={() => setWebhooksOpen(false)}
                  className="btn-secondary py-2 px-4 text-xs"
                >
                  Close
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* E. Individual Email Log Detail Modal */}
      {detailLog && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-[#010D47]/60 p-4"
          role="dialog"
          aria-modal="true"
        >
          <div className="w-full max-w-lg rounded-3xl bg-white shadow-2xl border border-[#00FFFF]/30 overflow-hidden">
            <div className="flex items-center justify-between bg-[#010D47] px-6 py-4 text-white">
              <h3 className="text-base font-bold">
                Email Delivery Details (#{detailLog.id})
              </h3>
              <button
                type="button"
                onClick={() => setDetailLog(null)}
                className="rounded-lg p-1 text-slate-300 hover:text-white cursor-pointer"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="p-6 space-y-3 text-xs sm:text-sm">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <span className="text-slate-500 font-semibold">Recipient:</span>
                  <p className="font-bold text-[#010D47]">{detailLog.recipient_name}</p>
                  <p className="font-mono text-xs text-slate-600">{detailLog.recipient_email}</p>
                </div>
                <div>
                  <span className="text-slate-500 font-semibold">Status:</span>
                  <p className="font-bold text-[#010D47]">
                    {detailLog.status} ({detailLog.attempts} attempts)
                  </p>
                  <p className="text-xs text-slate-500">
                    Provider: {detailLog.provider_used || 'RESEND'}
                  </p>
                </div>
              </div>
              {detailLog.provider_message_id && (
                <div>
                  <span className="text-slate-500 font-semibold">Resend Message ID:</span>
                  <p className="font-mono text-xs text-[#010D47]">{detailLog.provider_message_id}</p>
                </div>
              )}
              {detailLog.last_webhook_event_type && (
                <div>
                  <span className="text-slate-500 font-semibold">Last Webhook Event:</span>
                  <p className="font-mono text-xs text-[#010D47]">
                    {detailLog.last_webhook_event_type}
                  </p>
                </div>
              )}
              <div>
                <span className="text-slate-500 font-semibold">Subject:</span>
                <p className="font-semibold text-[#010D47]">{detailLog.subject}</p>
              </div>
              {detailLog.error_message && (
                <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-800">
                  <strong>Error Details:</strong> {detailLog.error_message}
                </div>
              )}
              <div className="flex justify-end pt-2">
                <button
                  type="button"
                  onClick={() => setDetailLog(null)}
                  className="btn-secondary py-2 px-4 text-xs"
                >
                  Close
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={confirmSendAllOpen}
        title="Send Notifications to All Registered Students?"
        message={`This will send individual emails via Resend HTTPS API to ${overview?.eligible_students_count ?? 0} eligible registered student(s) using their email addresses in PostgreSQL. Students who already received an email will be skipped automatically.`}
        confirmLabel="Confirm & Send Emails"
        cancelLabel="Cancel"
        loadingLabel="Sending..."
        loading={sendingAll}
        onCancel={() => {
          if (!sendingAll) setConfirmSendAllOpen(false)
        }}
        onConfirm={handleConfirmSendAll}
      />
    </div>
  )
}
