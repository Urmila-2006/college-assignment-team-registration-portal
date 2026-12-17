import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { ArrowLeft, BookOpen, Crown, Eye, GraduationCap, Trash2, Users } from 'lucide-react'
import { api } from '../../services/api'
import AlertBanner from '../../components/AlertBanner'
import ConfirmDialog from '../../components/ConfirmDialog'
import { TeamDetailsSkeleton } from '../../components/Skeletons'

export default function AdminFacultyDetailsPage() {
  const { facultyId } = useParams()
  const [faculty, setFaculty] = useState(null)
  const [teamSizeFilter, setTeamSizeFilter] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [unallocTeam, setUnallocTeam] = useState(null)
  const [unallocating, setUnallocating] = useState(false)

  const loadDetails = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const data = await api.getFacultyDetails(
        facultyId,
        teamSizeFilter ? Number(teamSizeFilter) : null
      )
      setFaculty(data)
    } catch (err) {
      setError(err.message || 'Unable to load faculty details.')
    } finally {
      setLoading(false)
    }
  }, [facultyId, teamSizeFilter])

  useEffect(() => {
    loadDetails()
  }, [loadDetails])

  const handleConfirmUnallocate = async () => {
    if (!unallocTeam) return
    setUnallocating(true)
    setError('')
    setNotice('')
    try {
      const res = await api.unallocateTeamFromFaculty(unallocTeam.team_id)
      setNotice(res.message || `Removed allocation for Team ${unallocTeam.team_number}.`)
      setUnallocTeam(null)
      await loadDetails()
    } catch (err) {
      setError(err.message || 'Failed to remove team allocation.')
      setUnallocTeam(null)
    } finally {
      setUnallocating(false)
    }
  }

  if (loading && !faculty) return <TeamDetailsSkeleton />
  if (error) {
    return (
      <div className="mx-auto max-w-5xl p-6 space-y-4">
        <AlertBanner type="error">{error}</AlertBanner>
        <Link to="/admin/faculty" className="text-sm font-bold text-[#010D47] hover:underline">
          ← Back to Faculty Management
        </Link>
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-6 sm:px-6 lg:px-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          to="/admin/faculty"
          className="inline-flex items-center gap-1.5 text-sm font-bold text-[#010D47] hover:text-[#FF6600]"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Faculty Management
        </Link>
        <span
          className={`rounded-full px-3 py-1 text-xs font-bold ${
            faculty.status === 'Active'
              ? 'bg-emerald-100 text-emerald-800'
              : 'bg-slate-200 text-slate-700'
          }`}
        >
          {faculty.status}
        </span>
      </div>

      {/* Faculty Profile Banner */}
      {notice && <AlertBanner type="success">{notice}</AlertBanner>}
      <div className="rounded-3xl border border-slate-200 bg-white shadow-sm overflow-hidden">
        <div className="bg-[#010D47] px-6 py-6 text-white sm:px-8 border-b border-[#00FFFF]/25">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-white/10 text-[#00FFFF]">
                <GraduationCap className="h-6 w-6" />
              </div>
              <div>
                <p className="text-xs font-mono font-bold text-[#00FFFF]">
                  S.No {faculty.original_serial_number} • {faculty.faculty_code} • {faculty.department}
                </p>
                <h1 className="text-xl sm:text-2xl font-extrabold text-white">
                  {faculty.name}
                </h1>
                <p className="text-xs sm:text-sm text-slate-200">
                  {[faculty.designation, faculty.email, faculty.mobile].filter(Boolean).join(' • ') ||
                    'Department Faculty Supervisor'}
                </p>
              </div>
            </div>
          </div>
        </div>

        <div className="p-5 sm:p-6 space-y-6">
          {/* KPI Strip */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
            {[
              { label: 'Total Teams', val: faculty.total_teams },
              { label: '2P Teams', val: faculty.two_p_teams },
              { label: '3P Teams', val: faculty.three_p_teams },
              { label: '4P Teams', val: faculty.four_p_teams },
              { label: 'Total Students', val: faculty.total_students },
            ].map((kpi) => (
              <div key={kpi.label} className="rounded-2xl border border-slate-200 bg-[#F5F7FC] p-3.5 text-center">
                <p className="text-[11px] font-bold uppercase text-slate-500">{kpi.label}</p>
                <p className="mt-1 text-2xl font-black text-[#010D47]">{kpi.val}</p>
              </div>
            ))}
          </div>

          {/* Academic Subjects & Responsibilities */}
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div className="rounded-2xl border border-slate-200 p-4 space-y-2">
              <h2 className="text-sm font-bold text-[#010D47] flex items-center gap-2">
                <BookOpen className="h-4 w-4 text-[#FF6600]" />
                Subjects Handled &amp; Academic Details
              </h2>
              <p className="text-xs text-slate-600">
                Year: <strong>{faculty.year || '—'}</strong> • Semester:{' '}
                <strong>{faculty.semester || '—'}</strong> • Section:{' '}
                <strong>{faculty.section || '—'}</strong>
              </p>
              {faculty.subjects?.length ? (
                <ul className="space-y-1 text-xs text-slate-700">
                  {faculty.subjects.map((sub) => (
                    <li key={`${sub.subject_order}-${sub.subject_name}`}>
                      <span className="font-bold text-[#010D47]">Subject {sub.subject_order}:</span>{' '}
                      {sub.subject_name}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-xs text-slate-500">{faculty.subjects_assigned || 'No subjects listed.'}</p>
              )}
            </div>

            <div className="rounded-2xl border border-slate-200 p-4 space-y-2">
              <h2 className="text-sm font-bold text-[#010D47]">
                Additional Administrative Responsibilities
              </h2>
              <p className="text-xs text-slate-700 leading-relaxed">
                {faculty.admin_responsibilities || 'None recorded.'}
              </p>
            </div>
          </div>

          {/* Assigned Teams + Size Filter */}
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-base font-bold text-[#010D47] flex items-center gap-2">
                <Users className="h-4 w-4 text-[#FF6600]" />
                Assigned Student Teams ({faculty.assigned_teams.length})
              </h2>
              <div className="flex gap-1.5">
                {[
                  { key: '', label: 'All' },
                  { key: '2', label: '2P Teams' },
                  { key: '3', label: '3P Teams' },
                  { key: '4', label: '4P Teams' },
                ].map((opt) => (
                  <button
                    key={opt.key || 'all'}
                    type="button"
                    onClick={() => setTeamSizeFilter(opt.key)}
                    className={`rounded-xl px-3 py-1.5 text-xs font-bold transition cursor-pointer ${
                      teamSizeFilter === opt.key
                        ? 'bg-[#010D47] text-[#00FFFF]'
                        : 'border border-slate-300 bg-white text-slate-700 hover:border-[#010D47]'
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>

            {faculty.assigned_teams.length === 0 ? (
              <div className="rounded-2xl border border-slate-200 bg-[#F5F7FC] p-6 text-center text-sm text-slate-500">
                No teams assigned under this filter.
              </div>
            ) : (
              <div className="space-y-3">
                {faculty.assigned_teams.map((t) => (
                  <div key={t.team_id} className="rounded-2xl border border-slate-200 p-4 space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-base font-extrabold text-[#010D47]">
                          {t.team_number}
                        </span>
                        <span className="rounded-full bg-[#010D47] px-2.5 py-0.5 text-[11px] font-bold text-[#00FFFF]">
                          {t.team_size}P
                        </span>
                        <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-bold text-emerald-800">
                          {t.is_locked ? 'Registered & Locked' : 'Pending'}
                        </span>
                      </div>
                      <div className="flex flex-wrap items-center gap-2">
                        <Link to={`/admin/teams/${t.team_id}`} className="btn-secondary py-1.5 px-3 text-xs">
                          <Eye className="h-3.5 w-3.5 text-[#00FFFF]" />
                          View Team Details
                        </Link>
                        <button
                          type="button"
                          onClick={() => setUnallocTeam(t)}
                          className="inline-flex items-center gap-1 rounded-xl border border-red-200 bg-red-50 px-2.5 py-1.5 text-xs font-bold text-red-700 hover:bg-red-100 transition cursor-pointer"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                          Remove Allocation
                        </button>
                      </div>
                    </div>
                    <p className="text-xs text-slate-600">
                      Team Leader: <strong className="text-[#010D47]">{t.leader_name}</strong> ({t.leader_registration_number})
                    </p>
                    <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                      {t.members.map((m) => (
                        <div key={m.id} className="rounded-xl bg-[#F5F7FC] px-3 py-2 text-xs flex items-center justify-between gap-2">
                          <span className="font-semibold text-[#010D47] flex items-center gap-1 truncate">
                            {m.is_leader && <Crown className="h-3.5 w-3.5 text-[#FF6600] shrink-0" />}
                            {m.student_name}
                          </span>
                          <span className="font-mono text-[11px] font-bold text-slate-600 shrink-0">
                            {m.registration_number} ({m.section})
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      <ConfirmDialog
        open={Boolean(unallocTeam)}
        title={
          unallocTeam
            ? `Remove Allocation — ${unallocTeam.team_number}`
            : 'Remove Team Allocation'
        }
        message={
          unallocTeam
            ? `Are you sure you want to remove ${faculty.name} from Team ${unallocTeam.team_number}?`
            : ''
        }
        confirmLabel="Remove Allocation"
        cancelLabel="Cancel"
        loading={unallocating}
        loadingLabel="Removing..."
        onCancel={() => setUnallocTeam(null)}
        onConfirm={handleConfirmUnallocate}
      />
    </div>
  )
}
