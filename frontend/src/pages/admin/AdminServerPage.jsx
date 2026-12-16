import { useCallback, useEffect, useState } from 'react'
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Play,
  RefreshCw,
  Server,
  ShieldCheck,
  Square,
} from 'lucide-react'
import { api } from '../../services/api'
import AlertBanner from '../../components/AlertBanner'
import ConfirmDialog from '../../components/ConfirmDialog'
import { AdminDashboardSkeleton } from '../../components/Skeletons'

const STATUS_BADGE = {
  Running: 'bg-emerald-100 text-emerald-800 border-emerald-200',
  Stopped: 'bg-slate-200 text-slate-800 border-slate-300',
  Starting: 'bg-amber-100 text-amber-800 border-amber-200',
  Stopping: 'bg-amber-100 text-amber-800 border-amber-200',
  Error: 'bg-red-100 text-red-800 border-red-200',
}

export default function AdminServerPage() {
  const [statusData, setStatusData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [actionResult, setActionResult] = useState(null)
  const [confirmAction, setConfirmAction] = useState(null) // 'START' | 'STOP' | null
  const [executing, setExecuting] = useState(false)

  const loadStatus = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const data = await api.getAdminServerStatus()
      setStatusData(data)
    } catch (err) {
      setError(err.message || 'Unable to retrieve server status.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadStatus()
  }, [loadStatus])

  const handleConfirmedAction = async () => {
    if (!confirmAction) return
    setExecuting(true)
    setActionResult(null)
    try {
      const res =
        confirmAction === 'START'
          ? await api.startAdminServer()
          : await api.stopAdminServer()
      setActionResult({
        ok: res.ok,
        message: res.message,
      })
      setConfirmAction(null)
      await loadStatus()
    } catch (err) {
      setActionResult({
        ok: false,
        message: err.message || `Failed to ${confirmAction.toLowerCase()} server.`,
      })
      setConfirmAction(null)
    } finally {
      setExecuting(false)
    }
  }

  if (loading && !statusData) {
    return <AdminDashboardSkeleton />
  }

  const badgeClass =
    STATUS_BADGE[statusData?.status] || STATUS_BADGE.Running

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-[#010D47]">
            Server Management
          </h1>
          <p className="text-sm text-slate-500">
            Monitor backend application status, database safety protections, and Railway control audit logs.
          </p>
        </div>

        <button
          type="button"
          onClick={loadStatus}
          disabled={loading}
          className="btn-secondary py-2 px-4 text-xs sm:text-sm"
        >
          <RefreshCw className={`h-4 w-4 text-[#00FFFF] ${loading ? 'animate-spin' : ''}`} />
          Refresh Status
        </button>
      </div>

      {error && <AlertBanner type="error">{error}</AlertBanner>}

      {actionResult && (
        <AlertBanner type={actionResult.ok ? 'success' : 'error'}>
          {actionResult.message}
        </AlertBanner>
      )}

      {statusData?.limitation_notice && (
        <AlertBanner type="warning" title="Railway Server Control Architecture Notice">
          {statusData.limitation_notice}
        </AlertBanner>
      )}

      {statusData && (
        <>
          {/* Status KPI Row */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="portal-card p-5 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold uppercase tracking-wide text-slate-500">
                  Server Status
                </span>
                <Server className="h-5 w-5 text-[#010D47]" />
              </div>
              <div>
                <span
                  className={`inline-flex rounded-full border px-3 py-1 text-sm font-extrabold ${badgeClass}`}
                >
                  {statusData.status}
                </span>
              </div>
            </div>

            <div className="portal-card p-5 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold uppercase tracking-wide text-slate-500">
                  Server Health Status
                </span>
                <Activity className="h-5 w-5 text-emerald-600" />
              </div>
              <p className="text-sm font-bold text-[#010D47]">
                {statusData.health_status}
              </p>
            </div>

            <div className="portal-card p-5 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold uppercase tracking-wide text-slate-500">
                  Last Started Time
                </span>
                <Clock className="h-5 w-5 text-[#010D47]" />
              </div>
              <p className="text-xs sm:text-sm font-bold text-[#010D47]">
                {statusData.last_started_at
                  ? new Date(statusData.last_started_at).toLocaleString()
                  : 'Not recorded'}
              </p>
            </div>

            <div className="portal-card p-5 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold uppercase tracking-wide text-slate-500">
                  Last Stopped Time
                </span>
                <Clock className="h-5 w-5 text-[#FF6600]" />
              </div>
              <p className="text-xs sm:text-sm font-bold text-[#010D47]">
                {statusData.last_stopped_at
                  ? new Date(statusData.last_stopped_at).toLocaleString()
                  : 'Not recorded'}
              </p>
            </div>
          </div>

          {/* Controls Card */}
          <div className="portal-card p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <h2 className="text-base font-bold text-[#010D47]">
                  Application Service Controls ({statusData.provider})
                </h2>
                <p className="text-xs text-slate-500 mt-1">
                  {statusData.message}
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-3">
                <button
                  type="button"
                  disabled={executing || (!statusData.configured && !statusData.can_start_independently)}
                  onClick={() => setConfirmAction('START')}
                  className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-5 py-2.5 text-sm font-bold text-white hover:bg-emerald-700 disabled:bg-slate-200 disabled:text-slate-500 disabled:cursor-not-allowed transition cursor-pointer"
                >
                  <Play className="h-4 w-4" />
                  Start Server
                </button>

                <button
                  type="button"
                  disabled={executing || !statusData.can_stop}
                  onClick={() => setConfirmAction('STOP')}
                  className="inline-flex items-center gap-2 rounded-xl bg-red-600 px-5 py-2.5 text-sm font-bold text-white hover:bg-red-700 disabled:bg-slate-200 disabled:text-slate-500 disabled:cursor-not-allowed transition cursor-pointer"
                >
                  <Square className="h-4 w-4" />
                  Stop Server
                </button>
              </div>
            </div>

            <div className="flex flex-wrap gap-3 pt-2 border-t border-slate-200 text-xs">
              <span
                className={`inline-flex items-center gap-1 rounded-full px-3 py-1 font-semibold ${
                  statusData.database_protected
                    ? 'bg-emerald-100 text-emerald-800'
                    : 'bg-red-100 text-red-800'
                }`}
              >
                <ShieldCheck className="h-3.5 w-3.5" />
                PostgreSQL Database Protected:{' '}
                {statusData.database_protected ? 'Yes' : 'Blocked'}
              </span>
              <span
                className={`inline-flex items-center gap-1 rounded-full px-3 py-1 font-semibold ${
                  statusData.configured
                    ? 'bg-emerald-100 text-emerald-800'
                    : 'bg-amber-100 text-amber-800'
                }`}
              >
                <CheckCircle2 className="h-3.5 w-3.5" />
                Railway Service API:{' '}
                {statusData.configured ? 'Configured' : 'Not Configured'}
              </span>
              <span
                className={`inline-flex items-center gap-1 rounded-full px-3 py-1 font-semibold ${
                  statusData.can_start_independently
                    ? 'bg-emerald-100 text-emerald-800'
                    : 'bg-slate-100 text-slate-700'
                }`}
              >
                <AlertTriangle className="h-3.5 w-3.5" />
                Independent Controller:{' '}
                {statusData.can_start_independently ? 'Connected' : 'Standalone Mode'}
              </span>
            </div>
          </div>

          {/* Audit Log Table */}
          <div className="portal-card p-6 space-y-4">
            <div>
              <h2 className="text-base font-bold text-[#010D47]">
                Administrator Server Action Audit Log
              </h2>
              <p className="text-xs text-slate-500">
                Permanent record of server control attempts in PostgreSQL.
              </p>
            </div>

            <div className="overflow-x-auto rounded-xl border border-slate-200">
              <table className="min-w-full divide-y divide-slate-200 text-xs">
                <thead className="bg-[#010D47] text-white uppercase tracking-wider">
                  <tr>
                    <th className="px-3 py-2.5 text-left">Timestamp</th>
                    <th className="px-3 py-2.5 text-left">Administrator</th>
                    <th className="px-3 py-2.5 text-left">Action</th>
                    <th className="px-3 py-2.5 text-left">Result</th>
                    <th className="px-3 py-2.5 text-left">Details</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 bg-white">
                  {statusData.audit_logs.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="px-4 py-6 text-center text-slate-500">
                        No server management actions recorded yet.
                      </td>
                    </tr>
                  ) : (
                    statusData.audit_logs.map((log) => (
                      <tr key={log.id} className="hover:bg-slate-50/70">
                        <td className="px-3 py-2.5 whitespace-nowrap text-slate-600">
                          {new Date(log.created_at).toLocaleString()}
                        </td>
                        <td className="px-3 py-2.5 font-semibold text-[#010D47]">
                          {log.admin_username}
                        </td>
                        <td className="px-3 py-2.5 font-bold text-[#010D47]">
                          {log.action}
                        </td>
                        <td className="px-3 py-2.5">
                          <span
                            className={`inline-flex rounded-full px-2.5 py-0.5 font-bold ${
                              log.status === 'SUCCESS'
                                ? 'bg-emerald-100 text-emerald-800'
                                : log.status === 'UNCONFIGURED'
                                ? 'bg-amber-100 text-amber-800'
                                : 'bg-red-100 text-red-800'
                            }`}
                          >
                            {log.status}
                          </span>
                        </td>
                        <td className="px-3 py-2.5 text-slate-700">
                          {log.details || '—'}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}

      <ConfirmDialog
        open={Boolean(confirmAction)}
        title={
          confirmAction === 'STOP'
            ? 'Confirm Stopping Application Server?'
            : 'Confirm Starting Application Server?'
        }
        message={
          confirmAction === 'STOP'
            ? 'Warning: Stopping the Railway backend application service will temporarily make the Student Portal unavailable until started again. PostgreSQL database and student/team data will NOT be stopped.'
            : 'This will trigger an authorized start/redeploy of the Railway backend application service (PostgreSQL database will not be affected).'
        }
        confirmText={
          executing
            ? 'Processing...'
            : confirmAction === 'STOP'
            ? 'Yes, Stop Backend Server'
            : 'Yes, Start Backend Server'
        }
        onConfirm={handleConfirmedAction}
        onCancel={() => {
          if (!executing) setConfirmAction(null)
        }}
        loading={executing}
      />
    </div>
  )
}
