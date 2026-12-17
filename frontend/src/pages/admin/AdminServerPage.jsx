import { useCallback, useEffect, useState } from 'react'
import {
  Activity,
  Clock,
  Loader2,
  Play,
  RefreshCw,
  Server,
  ShieldCheck,
  Square,
  UserCheck,
} from 'lucide-react'
import { api } from '../../services/api'
import AlertBanner from '../../components/AlertBanner'
import ConfirmDialog from '../../components/ConfirmDialog'
import { AdminDashboardSkeleton } from '../../components/Skeletons'

const STATUS_BADGE = {
  RUNNING: 'bg-emerald-100 text-emerald-800 border-emerald-300',
  STOPPED: 'bg-red-100 text-red-800 border-red-300',
  STARTING: 'bg-amber-100 text-amber-800 border-amber-300',
  STOPPING: 'bg-amber-100 text-amber-800 border-amber-300',
}

const STATUS_DOT = {
  RUNNING: 'bg-emerald-500',
  STOPPED: 'bg-red-500',
  STARTING: 'bg-amber-500 animate-pulse',
  STOPPING: 'bg-amber-500 animate-pulse',
}

export default function AdminServerPage() {
  const [statusData, setStatusData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [actionResult, setActionResult] = useState(null)
  const [confirmStopTarget, setConfirmStopTarget] = useState(null)
  const [pendingAction, setPendingAction] = useState(null) // e.g. 'team_selection:START'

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

  const handleStartServer = async (target = 'team_selection') => {
    if (pendingAction) return
    const canStart =
      target === 'faculty_selection'
        ? statusData?.faculty_can_start
        : statusData?.can_start
    if (!canStart) return
    setPendingAction(`${target}:START`)
    setActionResult(null)
    try {
      const res =
        target === 'faculty_selection'
          ? await api.startFacultySelectionServer()
          : await api.startTeamSelectionServer()
      setActionResult({
        ok: res.ok,
        message: res.message,
      })
      await loadStatus()
    } catch (err) {
      setActionResult({
        ok: false,
        message: err.message || 'Failed to start the server.',
      })
    } finally {
      setPendingAction(null)
    }
  }

  const handleConfirmedStop = async () => {
    if (pendingAction || !confirmStopTarget) return
    const target = confirmStopTarget
    setPendingAction(`${target}:STOP`)
    setActionResult(null)
    try {
      const res =
        target === 'faculty_selection'
          ? await api.stopFacultySelectionServer()
          : await api.stopTeamSelectionServer()
      setActionResult({
        ok: res.ok,
        message: res.message,
      })
      setConfirmStopTarget(null)
      await loadStatus()
    } catch (err) {
      setActionResult({
        ok: false,
        message: err.message || 'Failed to stop the server.',
      })
      setConfirmStopTarget(null)
    } finally {
      setPendingAction(null)
    }
  }

  if (loading && !statusData) {
    return <AdminDashboardSkeleton />
  }

  const teamRawStatus = (
    statusData?.team_selection_status ||
    statusData?.portal_status ||
    statusData?.status ||
    'RUNNING'
  ).toUpperCase()
  const facultyRawStatus = (
    statusData?.faculty_selection_status || 'RUNNING'
  ).toUpperCase()

  const displayStatus =
    pendingAction === 'team_selection:START'
      ? 'STARTING'
      : pendingAction === 'team_selection:STOP'
      ? 'STOPPING'
      : teamRawStatus

  const facultyDisplayStatus =
    pendingAction === 'faculty_selection:START'
      ? 'STARTING'
      : pendingAction === 'faculty_selection:STOP'
      ? 'STOPPING'
      : facultyRawStatus

  const badgeClass = STATUS_BADGE[displayStatus] || STATUS_BADGE.RUNNING
  const dotClass = STATUS_DOT[displayStatus] || STATUS_DOT.RUNNING
  const isBusy = Boolean(pendingAction)

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-[#010D47]">
            Server Management
          </h1>
          <p className="text-sm text-slate-500">
            Control Student Portal availability while keeping Administrator access and PostgreSQL data online.
          </p>
        </div>

        <button
          type="button"
          onClick={loadStatus}
          disabled={loading || isBusy}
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
                  className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-sm font-extrabold ${badgeClass}`}
                >
                  {isBusy ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <span className={`h-2.5 w-2.5 rounded-full ${dotClass}`} />
                  )}
                  {displayStatus}
                </span>
              </div>
            </div>

            <div className="portal-card p-5 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold uppercase tracking-wide text-slate-500">
                  Database Health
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
                <Clock className="h-5 w-5 text-emerald-600" />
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
                <Clock className="h-5 w-5 text-red-600" />
              </div>
              <p className="text-xs sm:text-sm font-bold text-[#010D47]">
                {statusData.last_stopped_at
                  ? new Date(statusData.last_stopped_at).toLocaleString()
                  : 'Not recorded'}
              </p>
            </div>
          </div>

          {/* Independent Start / Stop Controls Cards */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {[
              {
                key: 'team_selection',
                title: 'Team Selection Server',
                status: displayStatus,
                canStart: statusData.can_start,
                canStop: statusData.can_stop,
                message: statusData.message,
                lastStarted: statusData.last_started_at,
                lastStopped: statusData.last_stopped_at,
              },
              {
                key: 'faculty_selection',
                title: 'Faculty Selection Server',
                status: facultyDisplayStatus,
                canStart: statusData.faculty_can_start,
                canStop: statusData.faculty_can_stop,
                message:
                  statusData.faculty_message ||
                  'Controls Faculty Selection and team allocation availability.',
                lastStarted: statusData.faculty_last_started_at,
                lastStopped: statusData.faculty_last_stopped_at,
              },
            ].map((srv) => {
              const srvBadge = STATUS_BADGE[srv.status] || STATUS_BADGE.RUNNING
              const srvDot = STATUS_DOT[srv.status] || STATUS_DOT.RUNNING
              return (
                <div key={srv.key} className="portal-card p-6 space-y-4">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <h2 className="text-base font-bold text-[#010D47]">
                          {srv.title}
                        </h2>
                        <span
                          className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-extrabold ${srvBadge}`}
                        >
                          <span className={`h-2 w-2 rounded-full ${srvDot}`} />
                          {srv.status}
                        </span>
                      </div>
                      <p className="text-xs text-slate-600 mt-1">{srv.message}</p>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-100">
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
                        disabled={isBusy || !srv.canStart}
                        onClick={() => handleStartServer(srv.key)}
                        className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2 text-xs sm:text-sm font-bold text-white shadow-xs hover:bg-emerald-700 disabled:bg-slate-200 disabled:text-slate-500 disabled:cursor-not-allowed transition cursor-pointer"
                      >
                        {pendingAction === `${srv.key}:START` ? (
                          <Loader2 className="h-4 w-4 animate-spin" />
                        ) : (
                          <Play className="h-4 w-4" />
                        )}
                        Start Server
                      </button>

                      <button
                        type="button"
                        disabled={isBusy || !srv.canStop}
                        onClick={() => setConfirmStopTarget(srv.key)}
                        className="inline-flex items-center gap-2 rounded-xl bg-red-600 px-4 py-2 text-xs sm:text-sm font-bold text-white shadow-xs hover:bg-red-700 disabled:bg-slate-200 disabled:text-slate-500 disabled:cursor-not-allowed transition cursor-pointer"
                      >
                        {pendingAction === `${srv.key}:STOP` ? (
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

          {/* Protection Badges */}
          <div className="portal-card p-4 flex flex-wrap gap-3 text-xs">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-100 px-3 py-1 font-semibold text-emerald-800">
              <ShieldCheck className="h-3.5 w-3.5" />
              PostgreSQL &amp; Admin Portal Always Protected
            </span>
            {statusData.updated_by && (
              <span className="inline-flex items-center gap-1.5 rounded-full bg-[#F5F7FC] border border-slate-200 px-3 py-1 font-semibold text-[#010D47]">
                <UserCheck className="h-3.5 w-3.5 text-[#010D47]" />
                Last Updated By: {statusData.updated_by}
              </span>
            )}
          </div>

          {/* Audit Log Table */}
          <div className="portal-card p-6 space-y-4">
            <div>
              <h2 className="text-base font-bold text-[#010D47]">
                Administrator Server Action Audit Log
              </h2>
              <p className="text-xs text-slate-500">
                Permanent record of Student Portal start and stop actions stored in PostgreSQL.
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
        open={Boolean(confirmStopTarget)}
        title={
          confirmStopTarget === 'faculty_selection'
            ? 'Confirm Stopping Faculty Selection Server?'
            : 'Confirm Stopping Team Selection Server?'
        }
        message={
          confirmStopTarget === 'faculty_selection'
            ? 'Are you sure you want to stop the Faculty Selection Server? Faculty selection and team allocation operations will be disabled.'
            : 'Are you sure you want to stop the Team Selection Server? Students will no longer be able to access the Student Portal.'
        }
        confirmText={
          pendingAction?.endsWith(':STOP') ? 'Stopping...' : 'Yes, Stop Server'
        }
        onConfirm={handleConfirmedStop}
        onCancel={() => {
          if (!pendingAction) setConfirmStopTarget(null)
        }}
        loading={Boolean(pendingAction?.endsWith(':STOP'))}
      />
    </div>
  )
}
