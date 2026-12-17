import { useCallback, useEffect, useRef, useState } from 'react'
import { Plus, Search, UserPlus } from 'lucide-react'
import { api } from '../../services/api'
import {
  ALL_SECTIONS,
  EMAIL_REGEX,
  MOBILE_REGEX,
  REG_NO_REGEX,
  SECTION_REGEX,
  formatCgpaDisplay,
  isValidCgpa,
  isValidStudentName,
  normalizeEmail,
  normalizeMobile,
  normalizeName,
  normalizeRegNo,
  validateDobValue,
} from '../../services/validation'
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

  const lastFetchedAtRef = useRef(0)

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
  const [addFieldErrors, setAddFieldErrors] = useState({})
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
    lastFetchedAtRef.current = Date.now()
    fetchStudents()
  }, [fetchStudents])

  useEffect(() => {
    const handleVisibilityOrFocus = () => {
      if (
        document.visibilityState === 'visible' &&
        Date.now() - lastFetchedAtRef.current > 15000
      ) {
        lastFetchedAtRef.current = Date.now()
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

    const cleanReg = normalizeRegNo(formState.registration_number)
    const cleanName = normalizeName(formState.name)
    const cleanMobile = normalizeMobile(formState.mobile_number)
    const cleanEmail = normalizeEmail(formState.email)
    const cleanSection = String(formState.section || '').trim().toUpperCase()
    const fieldErrs = {}

    if (!REG_NO_REGEX.test(cleanReg)) {
      fieldErrs.registration_number = 'Enter a valid 10-character HTNO (e.g., 24091A0501).'
    }
    if (!isValidStudentName(cleanName)) {
      fieldErrs.name = 'Enter a valid student name (letters, spaces, . \' - only).'
    }
    const dobCheck = validateDobValue(formState.date_of_birth)
    if (!dobCheck.valid) {
      fieldErrs.date_of_birth = dobCheck.error
    }
    if (formState.gender !== 'Male' && formState.gender !== 'Female') {
      fieldErrs.gender = 'Please select Male or Female.'
    }
    if (!SECTION_REGEX.test(cleanSection)) {
      fieldErrs.section = 'Select a valid section (A1–A6).'
    }
    if (formState.mobile_number.trim() && !MOBILE_REGEX.test(cleanMobile)) {
      fieldErrs.mobile_number = 'Enter a valid 10-digit Indian mobile number starting with 6–9.'
    }
    if (formState.email.trim() && !EMAIL_REGEX.test(cleanEmail)) {
      fieldErrs.email = 'Enter a valid email address.'
    }
    if (formState.cgpa !== '' && !isValidCgpa(formState.cgpa)) {
      fieldErrs.cgpa = 'CGPA must be between 0.00 and 10.00 (up to 4 decimals).'
    }

    setAddFieldErrors(fieldErrs)
    if (Object.keys(fieldErrs).length > 0) {
      setAddError(Object.values(fieldErrs)[0])
      return
    }
    setAdding(true)

    try {
      const payload = {
        registration_number: cleanReg,
        name: cleanName,
        date_of_birth: formState.date_of_birth.trim(),
        gender: formState.gender || null,
        section: cleanSection || null,
        mobile_number: cleanMobile || null,
        email: cleanEmail || null,
        cgpa: formState.cgpa !== '' ? Number(formState.cgpa) : null,
      }
      const created = await api.addAdminStudent(payload)
      setAddSuccess(
        `Added ${created.name} (${created.registration_number}) successfully.`
      )
      setAddFieldErrors({})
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
                maxLength={10}
                value={formState.registration_number}
                onChange={(e) => {
                  setAddFieldErrors((prev) => ({ ...prev, registration_number: '' }))
                  setFormState({
                    ...formState,
                    registration_number: e.target.value.toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 10),
                  })
                }}
                placeholder="24091A0501"
                className={`w-full rounded-lg border px-3 py-2 text-sm ${addFieldErrors.registration_number ? 'border-red-400 bg-red-50/40' : 'border-slate-300'}`}
              />
              {addFieldErrors.registration_number && (
                <p className="mt-1 text-xs text-red-600">{addFieldErrors.registration_number}</p>
              )}
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase text-slate-600 mb-1">
                Student Name *
              </label>
              <input
                type="text"
                required
                value={formState.name}
                onChange={(e) => {
                  setAddFieldErrors((prev) => ({ ...prev, name: '' }))
                  setFormState({ ...formState, name: e.target.value })
                }}
                placeholder="Student Name"
                className={`w-full rounded-lg border px-3 py-2 text-sm ${addFieldErrors.name ? 'border-red-400 bg-red-50/40' : 'border-slate-300'}`}
              />
              {addFieldErrors.name && (
                <p className="mt-1 text-xs text-red-600">{addFieldErrors.name}</p>
              )}
            </div>

            <div>
              <DobInput
                id="admin-student-dob"
                name="admin_student_dob"
                label="Date of Birth *"
                placeholder="DD/MM/YYYY"
                value={formState.date_of_birth}
                error={addFieldErrors.date_of_birth}
                labelClassName="block text-xs font-semibold uppercase text-slate-600 mb-1"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 pr-9 text-sm"
                onChange={(formattedDob) => {
                  setAddFieldErrors((prev) => ({ ...prev, date_of_birth: '' }))
                  setFormState({ ...formState, date_of_birth: formattedDob })
                }}
              />
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase text-slate-600 mb-1">
                Gender *
              </label>
              <select
                required
                value={formState.gender}
                onChange={(e) => {
                  setAddFieldErrors((prev) => ({ ...prev, gender: '' }))
                  setFormState({ ...formState, gender: e.target.value })
                }}
                className={`w-full rounded-lg border px-3 py-2 text-sm ${addFieldErrors.gender ? 'border-red-400 bg-red-50/40' : 'border-slate-300'}`}
              >
                <option value="">Select gender</option>
                <option value="Male">Male</option>
                <option value="Female">Female</option>
              </select>
              {addFieldErrors.gender && (
                <p className="mt-1 text-xs text-red-600">{addFieldErrors.gender}</p>
              )}
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase text-slate-600 mb-1">
                Section *
              </label>
              <select
                required
                value={formState.section}
                onChange={(e) => {
                  setAddFieldErrors((prev) => ({ ...prev, section: '' }))
                  setFormState({ ...formState, section: e.target.value })
                }}
                className={`w-full rounded-lg border px-3 py-2 text-sm ${addFieldErrors.section ? 'border-red-400 bg-red-50/40' : 'border-slate-300'}`}
              >
                <option value="">Select Section (A1–A6)</option>
                {ALL_SECTIONS.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
              {addFieldErrors.section && (
                <p className="mt-1 text-xs text-red-600">{addFieldErrors.section}</p>
              )}
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase text-slate-600 mb-1">
                Mobile (Optional)
              </label>
              <input
                type="tel"
                maxLength={14}
                value={formState.mobile_number}
                onChange={(e) => {
                  setAddFieldErrors((prev) => ({ ...prev, mobile_number: '' }))
                  setFormState({
                    ...formState,
                    mobile_number: normalizeMobile(e.target.value).replace(/[^\d]/g, '').slice(0, 10),
                  })
                }}
                placeholder="10-digit mobile"
                className={`w-full rounded-lg border px-3 py-2 text-sm ${addFieldErrors.mobile_number ? 'border-red-400 bg-red-50/40' : 'border-slate-300'}`}
              />
              {addFieldErrors.mobile_number && (
                <p className="mt-1 text-xs text-red-600">{addFieldErrors.mobile_number}</p>
              )}
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase text-slate-600 mb-1">
                Email (Optional)
              </label>
              <input
                type="email"
                value={formState.email}
                onChange={(e) => {
                  setAddFieldErrors((prev) => ({ ...prev, email: '' }))
                  setFormState({ ...formState, email: e.target.value })
                }}
                onBlur={() => {
                  if (formState.email) {
                    setFormState((prev) => ({ ...prev, email: normalizeEmail(prev.email) }))
                  }
                }}
                placeholder="student@college.edu"
                className={`w-full rounded-lg border px-3 py-2 text-sm ${addFieldErrors.email ? 'border-red-400 bg-red-50/40' : 'border-slate-300'}`}
              />
              {addFieldErrors.email && (
                <p className="mt-1 text-xs text-red-600">{addFieldErrors.email}</p>
              )}
            </div>

            <div>
              <label className="block text-xs font-semibold uppercase text-slate-600 mb-1">
                CGPA (Optional)
              </label>
              <input
                type="number"
                step="0.0001"
                min="0"
                max="10"
                value={formState.cgpa}
                onChange={(e) => {
                  setAddFieldErrors((prev) => ({ ...prev, cgpa: '' }))
                  setFormState({ ...formState, cgpa: e.target.value })
                }}
                placeholder="8.5000"
                className={`w-full rounded-lg border px-3 py-2 text-sm ${addFieldErrors.cgpa ? 'border-red-400 bg-red-50/40' : 'border-slate-300'}`}
              />
              {addFieldErrors.cgpa && (
                <p className="mt-1 text-xs text-red-600">{addFieldErrors.cgpa}</p>
              )}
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
        <TableSkeleton rows={8} cols={9} />
      ) : (
        <>
          {/* Mobile Student Cards (< 768px) */}
          <div className="md:hidden space-y-3">
            {students.length === 0 ? (
              <div className="portal-card p-6 text-center text-sm text-slate-500">
                No students match your current search or filter.
              </div>
            ) : (
              students.map((s, idx) => (
                <div
                  key={s.id}
                  className="portal-card p-4 space-y-2.5"
                >
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="text-xs font-semibold text-slate-400">
                        #{(page - 1) * PAGE_SIZE + idx + 1} •{' '}
                        <span className="font-mono text-[#010D47]">
                          {s.registration_number}
                        </span>
                      </p>
                      <h3 className="text-sm font-bold text-[#010D47] break-words">
                        {s.name}
                      </h3>
                    </div>
                    {s.is_registered ? (
                      <span className="inline-flex rounded-full bg-emerald-100 px-2.5 py-0.5 text-[11px] font-bold text-emerald-800">
                        Registered{s.team_number ? ` (${s.team_number})` : ''}
                      </span>
                    ) : (
                      <span className="inline-flex rounded-full bg-[#FF6600]/12 px-2.5 py-0.5 text-[11px] font-bold text-[#FF6600]">
                        Not Registered
                      </span>
                    )}
                  </div>
                  <div className="flex flex-wrap items-center gap-3 text-xs text-slate-600">
                    <span>Gender: <strong className="text-[#010D47]">{s.gender || '—'}</strong></span>
                    <span>Section: <strong className="text-[#010D47]">{s.section || '—'}</strong></span>
                    <span>
                      CGPA:{' '}
                      <strong className="text-[#010D47]">
                        {s.cgpa !== null && s.cgpa !== undefined
                          ? formatCgpaDisplay(s.cgpa, '—')
                          : '—'}
                      </strong>
                    </span>
                  </div>
                  <div className="border-t border-slate-100 pt-2 text-xs text-slate-600 space-y-0.5 break-all">
                    <div>Email: {s.is_registered ? s.email || '—' : '—'}</div>
                    <div>Mobile: {s.is_registered ? s.mobile_number || '—' : '—'}</div>
                  </div>
                </div>
              ))
            )}
          </div>

          <div className="hidden md:block overflow-x-auto rounded-2xl border border-slate-200 bg-white shadow-sm">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-[#010D47] text-white">
                <tr className="text-left text-xs font-bold uppercase tracking-wider">
                  <th className="px-3 py-3">S.No</th>
                  <th className="px-3 py-3">Reg. No</th>
                  <th className="px-3 py-3">Student Name</th>
                  <th className="px-3 py-3">Gender</th>
                  <th className="px-3 py-3">Section</th>
                  <th className="px-3 py-3">CGPA</th>
                  <th className="px-3 py-3">Email Address</th>
                  <th className="px-3 py-3">Mobile Number</th>
                  <th className="px-3 py-3">Registration Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {students.length === 0 ? (
                  <tr>
                    <td
                      colSpan={9}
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
                      <td className="px-3 py-3 font-mono text-xs font-semibold text-[#010D47]">
                        {s.cgpa !== null && s.cgpa !== undefined
                          ? formatCgpaDisplay(s.cgpa, '—')
                          : '—'}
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
        </>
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
