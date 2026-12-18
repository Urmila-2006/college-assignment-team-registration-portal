import { useCallback, useEffect, useState } from 'react'
import { Link, Navigate } from 'react-router-dom'
import {
  Award,
  CheckCircle2,
  Clock,
  Crown,
  GraduationCap,
  Loader2,
  Lock,
  RefreshCw,
  Users,
} from 'lucide-react'
import { api } from '../../services/api'
import { useAuth } from '../../context/AuthContext'
import AlertBanner from '../../components/AlertBanner'
import ConfirmDialog from '../../components/ConfirmDialog'
import { FacultyGuideSkeleton } from '../../components/Skeletons'

export default function FacultyGuidePage() {
  const { user } = useAuth()
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState('')
  const [selectedFacultyId, setSelectedFacultyId] = useState(null)
  const [confirmOpen, setConfirmOpen] = useState(false)
  const [submitting, setSubmitting] = useState(false)

  const loadStatus = useCallback(async ({ silent = false } = {}) => {
    if (silent) {
      setRefreshing(true)
    } else {
      setLoading(true)
    }
    setError('')
    try {
      const res = await api.getFacultyGuideStatus()
      if (!res || typeof res !== 'object' || !res.team) {
        throw new Error('Unexpected response format from faculty guide service.')
      }
      setData(res)
      if (res.selection?.faculty_id) {
        setSelectedFacultyId(res.selection.faculty_id)
      }
    } catch (err) {
      console.error('[FacultyGuidePage] Failed to load faculty guide status:', err)
      setError(err?.message || 'Unable to load faculty guide selection status.')
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }, [])

  useEffect(() => {
    loadStatus()
  }, [loadStatus])

  const selectedFaculty = (data?.faculties || []).find(
    (f) => f.id === selectedFacultyId
  )

  const handleConfirmSubmit = async () => {
    if (!selectedFacultyId || submitting) return
    setSubmitting(true)
    setError('')
    try {
      await api.selectFacultyGuide(selectedFacultyId)
      setConfirmOpen(false)
      await loadStatus({ silent: true })
    } catch (err) {
      console.error('[FacultyGuidePage] Failed to submit faculty guide selection:', err)
      setConfirmOpen(false)
      setError(err?.message || 'Failed to submit faculty guide selection.')
      await loadStatus({ silent: true })
    } finally {
      setSubmitting(false)
    }
  }

  if (user && !user.has_submitted_team) {
    return <Navigate to="/rules" replace />
  }

  if (loading) {
    return <FacultyGuideSkeleton />
  }

  if (!data || !data.team) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-10 space-y-4">
        <AlertBanner type="error" title="Unable to load faculty details. Please try again.">
          {error || 'Faculty guide details are currently unavailable.'}
        </AlertBanner>
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={() => loadStatus()}
            className="btn-primary inline-flex py-2 px-5 text-sm"
          >
            <RefreshCw className="h-4 w-4" />
            Retry
          </button>
          <Link to="/status" className="btn-secondary inline-flex py-2 px-4 text-sm">
            Back to Team Status
          </Link>
        </div>
      </div>
    )
  }

  const {
    team,
    server_available: serverAvailable,
    already_selected: alreadySelected,
    selection,
  } = data
  const faculties = Array.isArray(data.faculties) ? data.faculties : []

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 space-y-6">
      {/* Team Summary Header Card */}
      <div className="rounded-3xl border border-slate-200 bg-white shadow-sm overflow-hidden">
        <div className="bg-[#010D47] px-6 py-6 text-white sm:px-8 border-b border-[#00FFFF]/30">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-[#00FFFF]/40 bg-white/10 px-3 py-1 text-xs font-bold text-[#00FFFF] mb-2">
                <Award className="h-3.5 w-3.5" />
                Assigned Team Number: {team.team_number}
              </span>
              <h1 className="text-2xl sm:text-3xl font-extrabold text-white">
                Faculty Guide Selection
              </h1>
              <p className="text-sm text-slate-200 mt-1">
                {team.team_size} Members • Sections:{' '}
                {[...new Set((team.members || []).map((m) => m.section))].join(', ')} • Leader:{' '}
                {team.leader_name} ({team.leader_registration_number})
              </p>
            </div>

            <button
              type="button"
              disabled={refreshing}
              onClick={() => loadStatus({ silent: true })}
              className="inline-flex items-center gap-2 rounded-xl border border-[#00FFFF]/40 bg-white/10 px-4 py-2 text-xs sm:text-sm font-bold text-[#00FFFF] hover:bg-white/20 disabled:opacity-60 transition cursor-pointer"
            >
              <RefreshCw className={`h-4 w-4 ${refreshing ? 'animate-spin' : ''}`} />
              {refreshing ? 'Refreshing...' : 'Refresh Status'}
            </button>
          </div>
        </div>

        {/* Team Members Compact Grid */}
        <div className="p-5 sm:p-6 bg-[#F5F7FC] border-b border-slate-200">
          <div className="flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider text-[#010D47] mb-3">
            <Users className="h-4 w-4 text-[#FF6600]" />
            Team Members ({team.team_size})
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {(team.members || []).map((m) => (
              <div
                key={m.id}
                className="rounded-2xl border border-slate-200 bg-white p-3.5 space-y-1"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs font-bold text-[#010D47]">
                    {m.registration_number}
                  </span>
                  {(m.is_leader || m.member_order === 1) && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-[#010D47] px-2 py-0.5 text-[10px] font-bold text-[#00FFFF]">
                      <Crown className="h-2.5 w-2.5 text-[#FF6600]" />
                      LEADER
                    </span>
                  )}
                </div>
                <p className="text-sm font-bold text-[#010D47] truncate">
                  {m.student_name}
                </p>
                <p className="text-[11px] text-slate-500">
                  {m.gender} • Section {m.section}
                </p>
              </div>
            ))}
          </div>
        </div>

        <div className="p-6 sm:p-8 space-y-6">
          {error && <AlertBanner type="error">{error}</AlertBanner>}

          {/* CASE 1: Already Selected (Locked Confirmation) */}
          {alreadySelected && selection ? (
            <div className="space-y-6">
              <div className="rounded-2xl border border-emerald-200 bg-emerald-50 p-6 text-center space-y-3">
                <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-emerald-100 text-emerald-700">
                  <CheckCircle2 className="h-8 w-8" />
                </div>
                <h2 className="text-xl sm:text-2xl font-extrabold text-emerald-900">
                  Faculty Guide Successfully Selected!
                </h2>
                <p className="text-xs sm:text-sm text-emerald-800 max-w-xl mx-auto">
                  Your faculty guide assignment is saved and locked in PostgreSQL. No further changes can be made by students.
                </p>
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                <div className="rounded-2xl border border-slate-200 bg-[#F5F7FC] p-4">
                  <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
                    Assigned Team Number
                  </p>
                  <p className="mt-1 text-lg font-black text-[#010D47]">
                    {selection.team_number}
                  </p>
                </div>
                <div className="rounded-2xl border border-slate-200 bg-[#F5F7FC] p-4">
                  <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
                    Selected Faculty Name
                  </p>
                  <p className="mt-1 text-lg font-black text-[#010D47]">
                    {selection.faculty_name}
                  </p>
                  <p className="text-xs text-slate-500">
                    {selection.faculty_department}
                    {selection.faculty_designation ? ` • ${selection.faculty_designation}` : ''}
                  </p>
                </div>
                <div className="rounded-2xl border border-slate-200 bg-[#F5F7FC] p-4">
                  <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
                    Selection Date and Time
                  </p>
                  <p className="mt-1 text-sm font-bold text-[#010D47]">
                    {new Date(selection.allocated_at).toLocaleString()}
                  </p>
                </div>
              </div>
            </div>
          ) : !serverAvailable ? (
            /* CASE 2: Faculty Selection Server is OFF */
            <div className="rounded-2xl border border-amber-200 bg-amber-50/70 p-8 text-center space-y-4">
              <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-full bg-amber-100 border border-amber-300 text-amber-700">
                <Lock className="h-8 w-8" />
              </div>
              <div className="space-y-2 max-w-xl mx-auto">
                <h2 className="text-xl sm:text-2xl font-extrabold text-[#010D47]">
                  Faculty Guide Selection Is Currently Not Available!
                </h2>
                <p className="text-sm text-slate-700 leading-relaxed">
                  Please wait. The college administration will notify you once faculty guide selection is activated.
                </p>
              </div>
              <div className="inline-flex items-center gap-2 rounded-full bg-white border border-amber-200 px-4 py-1.5 text-xs font-bold text-amber-800">
                <Clock className="h-3.5 w-3.5" />
                Waiting for Faculty Selection Server activation
              </div>
            </div>
          ) : (
            /* CASE 3: Faculty Selection Server is ON */
            <div className="space-y-6">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#010D47] text-[#00FFFF]">
                    <GraduationCap className="h-5 w-5" />
                  </div>
                  <div>
                    <h2 className="text-lg sm:text-xl font-extrabold text-[#010D47]">
                      Select Your Faculty Guide
                    </h2>
                    <p className="text-xs text-slate-500">
                      Choose one available faculty member below. Only one faculty guide selection is permitted per team.
                    </p>
                  </div>
                </div>
              </div>

              {faculties.length === 0 ? (
                <AlertBanner type="warning">
                  Faculty selection will be available soon.
                </AlertBanner>
              ) : (
                <>
                  <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
                    {faculties.map((fac) => {
                      const isSelected = selectedFacultyId === fac.id
                      const disabled = fac.is_full
                      return (
                        <label
                          key={fac.id}
                          className={`relative flex flex-col justify-between rounded-2xl border p-4 transition-all ${
                            disabled
                              ? 'border-slate-200 bg-slate-100/80 opacity-65 cursor-not-allowed'
                              : isSelected
                              ? 'border-[#010D47] bg-[#F5F7FC] ring-2 ring-[#010D47] cursor-pointer shadow-sm'
                              : 'border-slate-200 bg-white hover:border-[#010D47]/60 hover:shadow-xs cursor-pointer'
                          }`}
                        >
                          <div className="flex items-start justify-between gap-2.5">
                            <div className="min-w-0 space-y-1">
                              <p className="text-sm font-extrabold text-[#010D47] leading-snug">
                                {fac.name}
                              </p>
                              <p className="text-[11px] font-semibold text-slate-500">
                                {fac.department}
                                {fac.designation ? ` • ${fac.designation}` : ''}
                              </p>
                            </div>
                            <input
                              type="radio"
                              name="facultyGuide"
                              value={fac.id}
                              checked={isSelected}
                              disabled={disabled || submitting}
                              onChange={() => setSelectedFacultyId(fac.id)}
                              className="mt-1 h-4 w-4 shrink-0 accent-[#010D47] cursor-pointer disabled:cursor-not-allowed"
                            />
                          </div>

                          <div className="mt-3 pt-2.5 border-t border-slate-200/80 flex items-center justify-between gap-2 text-[11px]">
                            <span className="font-bold text-slate-600">
                              Teams: {fac.allocated_teams} / {fac.max_teams}
                            </span>
                            {disabled ? (
                              <span className="inline-flex rounded-full bg-red-100 border border-red-200 px-2 py-0.5 font-extrabold text-red-700">
                                Allocation Full
                              </span>
                            ) : (
                              <span className="inline-flex rounded-full bg-emerald-100 border border-emerald-200 px-2 py-0.5 font-extrabold text-emerald-800">
                                {fac.remaining_slots} Available
                              </span>
                            )}
                          </div>
                        </label>
                      )
                    })}
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-4 border-t border-slate-200 pt-5">
                    <div className="text-xs sm:text-sm text-slate-600">
                      {selectedFaculty ? (
                        <span>
                          Selected Guide:{' '}
                          <strong className="text-[#010D47]">
                            {selectedFaculty.name}
                          </strong>
                        </span>
                      ) : (
                        <span>Please select a faculty guide to proceed.</span>
                      )}
                    </div>

                    <button
                      type="button"
                      disabled={!selectedFacultyId || submitting}
                      onClick={() => setConfirmOpen(true)}
                      className="btn-primary py-2.5 px-6 text-sm disabled:opacity-50 disabled:cursor-not-allowed"
                    >
                      {submitting ? (
                        <>
                          <Loader2 className="h-4 w-4 animate-spin" />
                          Submitting...
                        </>
                      ) : (
                        'Submit Selection'
                      )}
                    </button>
                  </div>
                </>
              )}
            </div>
          )}
        </div>
      </div>

      <ConfirmDialog
        open={confirmOpen}
        title="Confirm Faculty Guide Selection?"
        message={
          selectedFaculty
            ? `Are you sure you want to select ${selectedFaculty.name} as the Faculty Guide for Team ${team.team_number}? Once submitted, this selection is locked and cannot be changed.`
            : ''
        }
        confirmLabel="Yes, Submit Selection"
        cancelLabel="Cancel"
        loading={submitting}
        loadingLabel="Submitting..."
        onCancel={() => {
          if (!submitting) setConfirmOpen(false)
        }}
        onConfirm={handleConfirmSubmit}
      />
    </div>
  )
}
