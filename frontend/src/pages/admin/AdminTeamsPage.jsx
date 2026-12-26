import { useCallback, useEffect, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { Eye, Search, Trash2 } from 'lucide-react'
import { api } from '../../services/api'
import { ALL_SECTIONS } from '../../services/validation'
import { TableSkeleton } from '../../components/Skeletons'
import AlertBanner from '../../components/AlertBanner'
import ConfirmDialog from '../../components/ConfirmDialog'

export default function AdminTeamsPage() {
  const location = useLocation()
  const [teams, setTeams] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [sizeFilter, setSizeFilter] = useState('')
  const [sectionFilter, setSectionFilter] = useState('')
  const [search, setSearch] = useState('')
  const [debouncedSearch, setDebouncedSearch] = useState('')
  const [page, setPage] = useState(1)
  const [totalPages, setTotalPages] = useState(1)
  const [totalCount, setTotalCount] = useState(0)
  const [clearTarget, setClearTarget] = useState(null)
  const [clearing, setClearing] = useState(false)
  const [confirmClearAllOpen, setConfirmClearAllOpen] = useState(false)
  const [clearingAll, setClearingAll] = useState(false)
  const [clearNotice, setClearNotice] = useState(location.state?.clearedMessage || '')

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(search)
      setPage(1)
    }, 250)
    return () => clearTimeout(timer)
  }, [search])

  const fetchTeams = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const data = await api.getAdminTeams({
        team_size: sizeFilter,
        section: sectionFilter,
        search: debouncedSearch.trim(),
        page,
        page_size: 20,
      })
      if (Array.isArray(data)) {
        setTeams(data)
        setTotalPages(1)
        setTotalCount(data.length)
      } else {
        setTeams(data.items || [])
        setTotalPages(data.total_pages || 1)
        setTotalCount(data.total || 0)
      }
    } catch (err) {
      setError(err.message || 'Failed to load teams.')
    } finally {
      setLoading(false)
    }
  }, [sizeFilter, sectionFilter, debouncedSearch, page])

  useEffect(() => {
    fetchTeams()
  }, [fetchTeams])

  const handleConfirmClearTeam = async () => {
    if (!clearTarget || clearing || clearingAll) return
    setClearing(true)
    setError('')
    setClearNotice('')
    try {
      const res = await api.clearAdminTeam(clearTarget.id)
      setClearTarget(null)
      setClearNotice(res.message)
      await fetchTeams()
    } catch (err) {
      setClearTarget(null)
      setError(err.message || 'Failed to clear team.')
    } finally {
      setClearing(false)
    }
  }

  const handleConfirmClearAllTeams = async () => {
    if (clearingAll || clearing) return
    setClearingAll(true)
    setError('')
    setClearNotice('')
    try {
      const res = await api.clearAllAdminTeams()
      setConfirmClearAllOpen(false)
      setClearNotice(res.message)
      setPage(1)
      await fetchTeams()
    } catch (err) {
      setConfirmClearAllOpen(false)
      setError(err.message || 'Failed to clear all teams.')
    } finally {
      setClearingAll(false)
    }
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-[#010D47]">
            Team Management
          </h1>
          <p className="text-sm text-slate-500">
            Filter registered teams by team size (2–4) or section (A1–A6), or search by Team ID, Registration Number, or Name.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-bold text-[#010D47]">
            Total Teams: <span className="text-[#FF6600]">{totalCount}</span>
          </div>
          <button
            type="button"
            disabled={loading || totalCount === 0 || clearingAll || clearing}
            onClick={() => setConfirmClearAllOpen(true)}
            className="inline-flex items-center gap-2 rounded-xl bg-red-600 px-4 py-2.5 text-xs sm:text-sm font-bold text-white shadow-xs hover:bg-red-700 disabled:bg-slate-200 disabled:text-slate-500 disabled:cursor-not-allowed transition cursor-pointer"
          >
            <Trash2 className="h-4 w-4" />
            {clearingAll ? 'Clearing All Teams...' : 'Clear All Teams'}
          </button>
        </div>
      </div>

      <div className="portal-card grid grid-cols-1 gap-3 p-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="relative lg:col-span-2">
          <Search className="h-4 w-4 text-slate-400 absolute left-3.5 top-3" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search Team ID, Reg. No, or Student Name..."
            className="w-full rounded-xl border border-slate-300 pl-10 pr-3 py-2 text-sm text-[#010D47] focus:border-[#010D47] focus:outline-none"
          />
        </div>

        <select
          value={sizeFilter}
          onChange={(e) => {
            setSizeFilter(e.target.value)
            setPage(1)
          }}
          className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
        >
          <option value="">All Sizes</option>
          <option value="2">2 Members</option>
          <option value="3">3 Members</option>
          <option value="4">4 Members</option>
        </select>

        <select
          value={sectionFilter}
          onChange={(e) => {
            setSectionFilter(e.target.value)
            setPage(1)
          }}
          className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
        >
          <option value="">All Sections (A1–A6)</option>
          {ALL_SECTIONS.map((s) => (
            <option key={s} value={s}>
              Section {s}
            </option>
          ))}
        </select>
      </div>

      {clearNotice && <AlertBanner type="success">{clearNotice}</AlertBanner>}
      {error && <AlertBanner type="error">{error}</AlertBanner>}

      {loading ? (
        <TableSkeleton rows={6} cols={9} />
      ) : (
        <>
          {/* Mobile Team Cards (< 768px) */}
          <div className="md:hidden space-y-3">
            {teams.length === 0 ? (
              <div className="portal-card p-6 text-center text-sm text-slate-500">
                No teams match the selected filters.
              </div>
            ) : (
              teams.map((team) => (
                <div key={team.id} className="portal-card p-4 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="font-mono text-base font-extrabold text-[#010D47]">
                        {team.team_number}
                      </span>
                      <span className="ml-2 text-xs font-semibold text-slate-500">
                        • {team.team_size} Members
                      </span>
                    </div>
                    <span className="text-xs text-slate-500">
                      {new Date(team.submitted_at).toLocaleDateString()}
                    </span>
                  </div>
                  <div className="text-xs">
                    <span className="font-semibold text-slate-500">Leader:</span>{' '}
                    <span className="font-bold text-[#010D47]">{team.leader_name}</span>{' '}
                    <span className="font-mono text-slate-500">({team.leader_registration_number})</span>
                  </div>
                  <div className="text-xs">
                    <span className="font-semibold text-slate-500">Faculty Mentor:</span>{' '}
                    {team.allocated_faculty_name ? (
                      <span className="font-bold text-emerald-700">{team.allocated_faculty_name}</span>
                    ) : (
                      <span className="text-amber-700 font-semibold">Unallocated</span>
                    )}
                  </div>
                  <div className="rounded-xl bg-[#F5F7FC] p-2.5 space-y-1 text-xs">
                    {team.members.map((m) => (
                      <div key={m.id} className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-slate-800 truncate">{m.student_name}</span>
                        <span className="shrink-0 font-mono text-[11px] font-bold text-[#010D47]">
                          {m.registration_number} ({m.section})
                        </span>
                      </div>
                    ))}
                  </div>
                  <div className="flex items-center justify-end gap-2 pt-1">
                    <Link
                      to={`/admin/teams/${team.id}`}
                      className="btn-secondary flex-1 py-2 px-3 text-xs"
                    >
                      <Eye className="h-3.5 w-3.5 text-[#00FFFF]" />
                      View Team
                    </Link>
                    <button
                      type="button"
                      onClick={() => setClearTarget(team)}
                      className="inline-flex min-h-[44px] items-center justify-center gap-1 rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-xs font-bold text-red-700 hover:bg-red-100 transition cursor-pointer"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                      Clear
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>

          <div className="hidden md:block overflow-x-auto rounded-2xl border border-slate-200 bg-white shadow-sm">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-[#010D47] text-white">
                <tr className="text-left text-xs font-bold uppercase tracking-wider">
                  <th className="px-4 py-3">Team ID</th>
                  <th className="px-4 py-3">Size</th>
                  <th className="px-4 py-3">Team Leader</th>
                  <th className="px-4 py-3">Members</th>
                  <th className="px-4 py-3">Reg. No</th>
                  <th className="px-4 py-3">Section</th>
                  <th className="px-4 py-3">Emails</th>
                  <th className="px-4 py-3">Registration Date</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {teams.length === 0 ? (
                  <tr>
                    <td
                      colSpan={9}
                      className="px-4 py-8 text-center text-sm text-slate-500"
                    >
                      No teams match the selected filters.
                    </td>
                  </tr>
                ) : (
                  teams.map((team) => (
                    <tr key={team.id} className="hover:bg-slate-50/70">
                      <td className="px-4 py-3 font-mono text-sm font-extrabold text-[#010D47]">
                        <div>{team.team_number}</div>
                        {team.allocated_faculty_name ? (
                          <div className="font-sans text-[11px] font-semibold text-emerald-700">
                            Mentor: {team.allocated_faculty_name}
                          </div>
                        ) : (
                          <div className="font-sans text-[11px] font-medium text-amber-700">
                            Unallocated
                          </div>
                        )}
                      </td>
                      <td className="px-4 py-3 font-semibold text-slate-800">
                        {team.team_size} Members
                      </td>
                      <td className="px-4 py-3">
                        <div className="font-semibold text-slate-900">
                          {team.leader_name}
                        </div>
                        <div className="font-mono text-xs text-slate-500">
                          {team.leader_registration_number}
                        </div>
                      </td>
                      <td className="px-4 py-3 text-xs">
                        <div className="space-y-1.5">
                          {team.members.map((m) => (
                            <div
                              key={m.id}
                              className="font-semibold text-slate-800 whitespace-nowrap leading-5"
                            >
                              {m.student_name}
                            </div>
                          ))}
                        </div>
                      </td>
                      <td className="px-4 py-3 text-xs">
                        <div className="space-y-1.5">
                          {team.members.map((m) => (
                            <div
                              key={m.id}
                              className="font-mono font-semibold text-[#010D47] whitespace-nowrap leading-5"
                            >
                              {m.registration_number}
                            </div>
                          ))}
                        </div>
                      </td>
                      <td className="px-4 py-3 text-xs">
                        <div className="space-y-1.5">
                          {team.members.map((m) => (
                            <div
                              key={m.id}
                              className="font-bold text-[#010D47] whitespace-nowrap leading-5"
                            >
                              {m.section}
                            </div>
                          ))}
                        </div>
                      </td>
                      <td className="px-4 py-3 text-xs">
                        {team.email_summary && team.email_summary.total_recipients > 0 ? (
                          <div className="flex flex-wrap gap-1">
                            <span className="rounded-full bg-emerald-100 px-2 py-0.5 font-bold text-emerald-800">
                              {team.email_summary.sent_count} Sent
                            </span>
                            {team.email_summary.failed_count > 0 && (
                              <span className="rounded-full bg-red-100 px-2 py-0.5 font-bold text-red-800">
                                {team.email_summary.failed_count} Failed
                              </span>
                            )}
                            {team.email_summary.pending_count > 0 && (
                              <span className="rounded-full bg-amber-100 px-2 py-0.5 font-bold text-amber-800">
                                {team.email_summary.pending_count} Pending
                              </span>
                            )}
                          </div>
                        ) : (
                          <span className="text-slate-400">Not Sent</span>
                        )}
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-500">
                        {new Date(team.submitted_at).toLocaleDateString()}
                      </td>
                      <td className="px-4 py-3 text-right">
                        <div className="inline-flex items-center gap-2">
                          <Link
                            to={`/admin/teams/${team.id}`}
                            className="btn-secondary py-1.5 px-3 text-xs"
                          >
                            <Eye className="h-3.5 w-3.5 text-[#00FFFF]" />
                            View Team
                          </Link>
                          <button
                            type="button"
                            onClick={() => setClearTarget(team)}
                            className="inline-flex items-center gap-1 rounded-xl border border-red-200 bg-red-50 px-3 py-1.5 text-xs font-bold text-red-700 hover:bg-red-100 transition cursor-pointer"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                            Clear Team
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </>
      )}

      {!loading && totalCount > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm">
          <span className="text-slate-600">
            Showing page <strong className="text-[#010D47]">{page}</strong> of{' '}
            <strong className="text-[#010D47]">{totalPages}</strong> ({totalCount} teams)
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              className="btn-outline py-1.5 px-3 text-xs disabled:opacity-40"
            >
              Previous
            </button>
            <button
              type="button"
              disabled={page >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              className="btn-secondary py-1.5 px-3 text-xs disabled:opacity-40"
            >
              Next
            </button>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(clearTarget)}
        title={clearTarget ? `Clear Team ${clearTarget.team_number}?` : 'Clear Team'}
        message={
          clearTarget
            ? `Clearing Team ${clearTarget.team_number} will remove this active team registration and release its ${clearTarget.team_size} student(s) (${clearTarget.members.map((m) => m.registration_number).join(', ')}) back to Not Registered status so they can form another team. Student records will NOT be deleted.`
            : ''
        }
        confirmLabel={clearing ? 'Clearing...' : `Yes, Clear ${clearTarget?.team_number || 'Team'}`}
        onConfirm={handleConfirmClearTeam}
        onCancel={() => {
          if (!clearing) setClearTarget(null)
        }}
        loading={clearing}
      />

      <ConfirmDialog
        open={confirmClearAllOpen}
        title={`Clear All Teams (${totalCount} Team${totalCount === 1 ? '' : 's'})?`}
        message={`Are you sure you want to clear all teams? This action will remove the existing team allocations (${totalCount} team(s) affected). This operation cannot be reversed automatically.`}
        confirmLabel="Confirm and Clear All Teams"
        cancelLabel="Cancel"
        loadingLabel="Clearing All Teams..."
        onConfirm={handleConfirmClearAllTeams}
        onCancel={() => {
          if (!clearingAll) setConfirmClearAllOpen(false)
        }}
        loading={clearingAll}
      />
    </div>
  )
}
