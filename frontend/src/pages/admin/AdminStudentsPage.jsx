import { useCallback, useEffect, useState } from 'react'
import { Plus, Search, UserPlus } from 'lucide-react'
import { api } from '../../services/api'
import { ALL_SECTIONS, validateDobValue } from '../../services/validation'
import AlertBanner from '../../components/AlertBanner'
import DobInput from '../../components/DobInput'
import { TableSkeleton } from '../../components/Skeletons'

export default function AdminStudentsPage() {
  const [students, setStudents] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const [search, setSearch] = useState('')
  const [debouncedSearch, setDebouncedSearch] = useState('')
  const [sectionFilter, setSectionFilter] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [page, setPage] = useState(1)
  const [totalPages, setTotalPages] = useState(1)
  const [totalCount, setTotalCount] = useState(0)

  const PAGE_SIZE = 25

  useEffect(() => {
    const timer = setTimeout(() => {
      setDebouncedSearch(search)
      setPage(1)
    }, 250)
    return () => clearTimeout(timer)
  }, [search])

  const [showAddForm, setShowAddForm] = useState(false)
  const [formState, setFormState] = useState({
    registration_number: '',
    name: '',
    date_of_birth: '',
    gender: '',
    section: '',
    mobile_number: '',
    email: '',
    cgpa: '',
  })
  const [addError, setAddError] = useState('')
  const [addSuccess, setAddSuccess] = useState('')
  const [adding, setAdding] = useState(false)

  const fetchStudents = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const data = await api.getAdminStudents({
        search: debouncedSearch.trim(),
        section: sectionFilter,
        status: statusFilter,
        page,
        page_size: PAGE_SIZE,
      })
      if (Array.isArray(data)) {
        setStudents(data)
        setTotalPages(1)
        setTotalCount(data.length)
      } else {
        setStudents(data.items || [])
        setTotalPages(data.total_pages || 1)
        setTotalCount(data.total || 0)
      }
    } catch (err) {
      setError(err.message || 'Failed to load students.')
    } finally {
      setLoading(false)
    }
  }, [debouncedSearch, sectionFilter, statusFilter, page])

  useEffect(() => {
    fetchStudents()
  }, [fetchStudents])

  useEffect(() => {
    const handleVisibilityOrFocus = () => {
      if (document.visibilityState === 'visible') {
        fetchStudents()
      }
    }
    window.addEventListener('focus', handleVisibilityOrFocus)
    document.addEventListener('visibilitychange', handleVisibilityOrFocus)
    return () => {
      window.removeEventListener('focus', handleVisibilityOrFocus)
      document.removeEventListener('visibilitychange', handleVisibilityOrFocus)
    }
  }, [fetchStudents])

  const handleAddStudent = async (e) => {
    e.preventDefault()
    setAddError('')
    setAddSuccess('')
    const dobCheck = validateDobValue(formState.date_of_birth)
    if (!dobCheck.valid) {
      setAddError(dobCheck.error)
      return
    }
    setAdding(true)

    try {
      const payload = {
        registration_number: formState.registration_number.trim().toUpperCase(),
        name: formState.name.trim(),
        date_of_birth: formState.date_of_birth.trim(),
        gender: formState.gender || null,
        section: formState.section || null,
        mobile_number: formState.mobile_number.trim() || null,
        email: formState.email.trim() || null,
        cgpa: formState.cgpa !== '' ? Number(formState.cgpa) : null,
      }
      const created = await api.addAdminStudent(payload)
      setAddSuccess(
        `Added ${created.name} (${created.registration_number}) successfully.`
      )
      setFormState({
        registration_number: '',
        name: '',
        date_of_birth: '',
        gender: '',
        section: '',
        mobile_number: '',
        email: '',
        cgpa: '',
      })
      fetchStudents()
    } catch (err) {
      setAddError(err.message || 'Could not add student.')
    } finally {
      setAdding(false)
    }
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-[#010D47]">
            Student Management
          </h1>
          <p className="text-sm text-slate-500">
            Search students by Registration Number (HTNO) or Name and filter by Section (A1–A6).
          </p>
        </div>

        <button
          type="button"
          onClick={() => {
            setShowAddForm((v) => !v)
            setAddError('')
            setAddSuccess('')
          }}
          className="btn-primary py-2.5 px-4 text-sm"
        >
          <UserPlus className="h-4 w-4" />
          {showAddForm ? 'Close Add Form' : 'Add Student'}
        </button>
      </div>

      {showAddForm && (
        <form
          onSubmit={handleAddStudent}
          className="portal-card p-6 space-y-4 border-[#010D47]/25"
        >
          <div className="flex items-center gap-2 text-base font-bold text-[#010D47]">
            <Plus className="h-5 w-5 text-[#FF6600]" />
            Add Individual Student
          </div>

          {addError && <AlertBanner type="error">{addError}</AlertBanner>}
          {addSuccess && <AlertBanner type="success">{addSuccess}</AlertBanner>}

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label className="block text-xs font-semibold uppercase text-slate-600 mb-1">
                Registration Number (HTNO) *
              </label>
              <input
                type="text"
                required
                value={formState.registration_number}
                onChange={(e) =>
                  setFormState({
                    ...formState,
                    registration_number: e.target.value.toUpperCase(),
                  })
                }
                placeholder="24091A0501"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase text-slate-600 mb-1">
                Student Name *
              </label>
              <input
                type="text"
                required
                value={formState.name}
                onChange={(e) =>
                  setFormState({ ...formState, name: e.target.value })
                }
                placeholder="Student Name"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <DobInput
                id="admin-student-dob"
                name="admin_student_dob"
                label="Date of Birth *"
                placeholder="DD/MM/YYYY"
                value={formState.date_of_birth}
                labelClassName="block text-xs font-semibold uppercase text-slate-600 mb-1"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 pr-9 text-sm"
                onChange={(formattedDob) =>
                  setFormState({ ...formState, date_of_birth: formattedDob })
                }
              />
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase text-slate-600 mb-1">
                Gender *
              </label>
              <select
                required
                value={formState.gender}
                onChange={(e) =>
                  setFormState({ ...formState, gender: e.target.value })
                }
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="">Select gender</option>
                <option value="Male">Male</option>
                <option value="Female">Female</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase text-slate-600 mb-1">
                Section *
              </label>
              <select
                required
                value={formState.section}
                onChange={(e) =>
                  setFormState({ ...formState, section: e.target.value })
                }
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="">Select Section (A1–A6)</option>
                {ALL_SECTIONS.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase text-slate-600 mb-1">
                Mobile (Optional)
              </label>
              <input
                type="text"
                value={formState.mobile_number}
                onChange={(e) =>
                  setFormState({ ...formState, mobile_number: e.target.value })
                }
                placeholder="10-digit mobile"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase text-slate-600 mb-1">
                Email (Optional)
              </label>
              <input
                type="email"
                value={formState.email}
                onChange={(e) =>
                  setFormState({ ...formState, email: e.target.value })
                }
                placeholder="student@college.edu"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase text-slate-600 mb-1">
                CGPA (Optional)
              </label>
              <input
                type="number"
                step="0.01"
                min="0"
                max="10"
                value={formState.cgpa}
                onChange={(e) =>
                  setFormState({ ...formState, cgpa: e.target.value })
                }
                placeholder="8.50"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={adding}
              className="btn-primary py-2 px-5"
            >
              {adding ? 'Adding...' : 'Save Student'}
            </button>
          </div>
        </form>
      )}

      {/* Search & Filter Bar */}
      <div className="portal-card grid grid-cols-1 gap-3 p-4 sm:grid-cols-4">
        <div className="relative sm:col-span-2">
          <Search className="h-4 w-4 text-slate-400 absolute left-3.5 top-3" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by Registration Number or Student Name..."
            className="w-full rounded-xl border border-slate-300 pl-10 pr-3 py-2 text-sm text-[#010D47] focus:border-[#010D47] focus:outline-none"
          />
        </div>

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

        <select
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value)
            setPage(1)
          }}
          className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
        >
          <option value="">All Registration Statuses</option>
          <option value="registered">Registered</option>
          <option value="unregistered">Not Registered</option>
        </select>
      </div>

      {error && <AlertBanner type="error">{error}</AlertBanner>}

      {loading ? (
        <TableSkeleton rows={8} cols={8} />
      ) : (
        <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white shadow-sm">
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-[#010D47] text-white">
              <tr className="text-left text-xs font-bold uppercase tracking-wider">
                <th className="px-3 py-3">S.No</th>
                <th className="px-3 py-3">Reg. No (HTNO)</th>
                <th className="px-3 py-3">Student Name</th>
                <th className="px-3 py-3">Gender</th>
                <th className="px-3 py-3">Section</th>
                <th className="px-3 py-3">Email Address</th>
                <th className="px-3 py-3">Mobile Number</th>
                <th className="px-3 py-3">Registration Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {students.length === 0 ? (
                <tr>
                  <td
                    colSpan={8}
                    className="px-4 py-8 text-center text-sm text-slate-500"
                  >
                    No students match your current search or filter.
                  </td>
                </tr>
              ) : (
                students.map((s, idx) => (
                  <tr key={s.id} className="hover:bg-slate-50/70">
                    <td className="px-3 py-3 text-xs font-semibold text-slate-500">
                      {(page - 1) * PAGE_SIZE + idx + 1}
                    </td>
                    <td className="px-3 py-3 font-mono text-xs font-bold text-slate-900">
                      {s.registration_number}
                    </td>
                    <td className="px-3 py-3 font-semibold text-slate-800">
                      {s.name}
                    </td>
                    <td className="px-3 py-3 text-xs text-slate-700">
                      {s.gender || '—'}
                    </td>
                    <td className="px-3 py-3">
                      {s.section ? (
                        <span className="inline-flex rounded-md bg-slate-100 px-2 py-0.5 text-xs font-bold text-[#010D47]">
                          {s.section}
                        </span>
                      ) : (
                        <span className="text-xs text-slate-400">—</span>
                      )}
                    </td>
                    <td className="px-3 py-3 text-xs text-slate-600">
                      {s.is_registered ? s.email || '—' : '—'}
                    </td>
                    <td className="px-3 py-3 font-mono text-xs text-slate-600">
                      {s.is_registered ? s.mobile_number || '—' : '—'}
                    </td>
                    <td className="px-3 py-3">
                      {s.is_registered ? (
                        <span className="inline-flex rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-bold text-emerald-800">
                          Registered{s.team_number ? ` (${s.team_number})` : ''}
                        </span>
                      ) : (
                        <span className="inline-flex rounded-full bg-[#FF6600]/12 px-2.5 py-0.5 text-xs font-bold text-[#FF6600]">
                          Not Registered
                        </span>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}

      {!loading && totalCount > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm">
          <span className="text-slate-600">
            Showing page <strong className="text-[#010D47]">{page}</strong> of{' '}
            <strong className="text-[#010D47]">{totalPages}</strong> ({totalCount} students)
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
    </div>
  )
}
