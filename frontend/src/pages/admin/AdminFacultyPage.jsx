import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  AlertTriangle,
  ArrowRightLeft,
  Copy,
  Download,
  Eye,
  FileSpreadsheet,
  FileText,
  GraduationCap,
  History,
  Layers,
  Play,
  Plus,
  Search,
  Server,
  Square,
  Trash2,
  Upload,
  UserCheck,
  UserX,
  Users,
} from 'lucide-react'
import { api } from '../../services/api'
import AlertBanner from '../../components/AlertBanner'
import ConfirmDialog from '../../components/ConfirmDialog'
import { FacultyDashboardSkeleton, TableSkeleton } from '../../components/Skeletons'
import {
  EMAIL_REGEX,
  MOBILE_REGEX,
  normalizeEmail,
  normalizeMobile,
  normalizeName,
} from '../../services/validation'

const TABS = [
  { key: 'dashboard', label: 'Faculty Dashboard', icon: Layers },
  { key: 'master', label: 'Faculty Master List', icon: GraduationCap },
  { key: 'allocations', label: 'Team Allocation', icon: ArrowRightLeft },
  { key: 'unallocated', label: 'Unallocated Teams', icon: Users },
  { key: 'reports', label: 'Faculty-wise Reports', icon: FileSpreadsheet },
]

const REPORT_CARDS = [
  {
    key: 'faculty_master',
    title: '1. Complete Faculty Master Report',
    desc: 'All verified faculty records with S.No, Faculty ID, department, and status.',
  },
  {
    key: 'team_allocation',
    title: '2. Faculty-wise Team Allocation Report',
    desc: 'S.No, Faculty Name, 2P Teams, 3P Teams, 4P Teams, Total Teams, and Total Students.',
  },
  {
    key: 'two_p_teams',
    title: '3. 2P Team Report',
    desc: 'All registered 2-member teams with assigned faculty supervision status.',
  },
  {
    key: 'three_p_teams',
    title: '4. 3P Team Report',
    desc: 'All registered 3-member teams with assigned faculty supervision status.',
  },
  {
    key: 'four_p_teams',
    title: '5. 4P Team Report',
    desc: 'All registered 4-member teams with assigned faculty supervision status.',
  },
  {
    key: 'unallocated_teams',
    title: '6. Unallocated Team Report',
    desc: 'All registered student teams currently awaiting faculty supervisor allocation.',
  },
  {
    key: 'faculty_workload',
    title: '7. Faculty Workload Report',
    desc: 'Workload ranking sorted by Total Teams and Total Students supervised.',
  },
]

const EMPTY_FACULTY_FORM = {
  original_serial_number: '',
  faculty_code: '',
  name: '',
  department: 'CSE',
  designation: '',
  subjects_assigned: '',
  year: '',
  semester: '',
  section: '',
  admin_responsibilities: '',
  email: '',
  mobile: '',
  status: 'Active',
}

export default function AdminFacultyPage() {
  const [activeTab, setActiveTab] = useState('dashboard')
  const [overview, setOverview] = useState(null)
  const [faculties, setFaculties] = useState([])
  const [allFacultiesForSelect, setAllFacultiesForSelect] = useState([])
  const [allocations, setAllocations] = useState([])
  const [history, setHistory] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  // Filters & sorting
  const [search, setSearch] = useState('')
  const [debouncedSearch, setDebouncedSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [hasTeamsFilter, setHasTeamsFilter] = useState('')
  const [sortBy, setSortBy] = useState('serial')
  const [sortDir, setSortDir] = useState('asc')
  const [page, setPage] = useState(1)
  const [totalPages, setTotalPages] = useState(1)
  const [totalCount, setTotalCount] = useState(0)

  // Dashboard Faculty-wise Allocation view state (matches reference layout)
  const [dashFacultySearch, setDashFacultySearch] = useState('')
  const [dashFacultyFilter, setDashFacultyFilter] = useState('all') // all | assigned | pending

  // Editable 2P/3P/4P team counts state
  const [countDrafts, setCountDrafts] = useState({})
  const [savingCountId, setSavingCountId] = useState(null)
  const [resettingCounts, setResettingCounts] = useState(false)

  // Team allocation filters
  const [teamSearch, setTeamSearch] = useState('')
  const [debouncedTeamSearch, setDebouncedTeamSearch] = useState('')
  const [allocStatusFilter, setAllocStatusFilter] = useState('') // '' | allocated | unallocated
  const [teamSizeFilter, setTeamSizeFilter] = useState('')
  const [allocFacultyFilter, setAllocFacultyFilter] = useState('')
  const [allocPage, setAllocPage] = useState(1)
  const [allocTotalPages, setAllocTotalPages] = useState(1)

  // Server Management (Student Portal Start/Stop directly inside Faculty Management)
  const [serverStatus, setServerStatus] = useState(null)
  const [serverActionLoading, setServerActionLoading] = useState(false)
  const [confirmStopServerOpen, setConfirmStopServerOpen] = useState(false)

  // Modals / forms
  const [showFacultyModal, setShowFacultyModal] = useState(false)
  const [editingFacultyId, setEditingFacultyId] = useState(null)
  const [facultyForm, setFacultyForm] = useState(EMPTY_FACULTY_FORM)
  const [facultyModalError, setFacultyModalError] = useState('')
  const [savingFaculty, setSavingFaculty] = useState(false)

  const [removeTarget, setRemoveTarget] = useState(null)
  const [removingFaculty, setRemovingFaculty] = useState(false)

  const [assignModalTeam, setAssignModalTeam] = useState(null)
  const [assignFacultyId, setAssignFacultyId] = useState('')
  const [assignReason, setAssignReason] = useState('')
  const [assigning, setAssigning] = useState(false)
  const [unallocateTarget, setUnallocateTarget] = useState(null)
  const [unallocating, setUnallocating] = useState(false)

  const [downloadingKey, setDownloadingKey] = useState('')
  const [importingExcel, setImportingExcel] = useState(false)
  const fileInputRef = useRef(null)

  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedSearch(search)
      setPage(1)
    }, 250)
    return () => clearTimeout(t)
  }, [search])

  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedTeamSearch(teamSearch)
      setAllocPage(1)
    }, 250)
    return () => clearTimeout(t)
  }, [teamSearch])

  const loadCoreData = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [ovData, listData, selectData, srvData] = await Promise.all([
        api.getFacultyOverview(),
        api.getFaculties({
          search: debouncedSearch.trim(),
          status: statusFilter,
          has_teams: hasTeamsFilter,
          sort_by: sortBy,
          sort_dir: sortDir,
          page,
          page_size: 25,
        }),
        api.getFaculties({ status: 'Active', sort_by: 'serial', sort_dir: 'asc' }),
        api.getAdminServerStatus().catch(() => null),
      ])
      setOverview(ovData)
      setFaculties(listData.items || [])
      setTotalPages(listData.total_pages || 1)
      setTotalCount(listData.total || 0)
      setAllFacultiesForSelect(Array.isArray(selectData) ? selectData : [])
      if (srvData) setServerStatus(srvData)
    } catch (err) {
      setError(err.message || 'Failed to load faculty data.')
    } finally {
      setLoading(false)
    }
  }, [debouncedSearch, statusFilter, hasTeamsFilter, sortBy, sortDir, page])

  const loadAllocationsAndHistory = useCallback(async () => {
    try {
      const statusMode = activeTab === 'unallocated' ? 'unallocated' : allocStatusFilter
      const [allocRes, histRes] = await Promise.all([
        api.getTeamAllocations({
          allocation_status: statusMode,
          faculty_id: allocFacultyFilter,
          team_size: teamSizeFilter,
          search: debouncedTeamSearch.trim(),
          page: allocPage,
          page_size: 20,
        }),
        api.getFacultyHistory({ limit: 40 }),
      ])
      setAllocations(allocRes.items || [])
      setAllocTotalPages(allocRes.total_pages || 1)
      setHistory(Array.isArray(histRes) ? histRes : [])
    } catch (err) {
      setError(err.message || 'Failed to load team allocations.')
    }
  }, [activeTab, allocStatusFilter, allocFacultyFilter, teamSizeFilter, debouncedTeamSearch, allocPage])

  useEffect(() => {
    loadCoreData()
  }, [loadCoreData])

  useEffect(() => {
    if (activeTab === 'allocations' || activeTab === 'unallocated') {
      loadAllocationsAndHistory()
    }
  }, [activeTab, loadAllocationsAndHistory])

  const refreshAll = async () => {
    await loadCoreData()
    if (activeTab === 'allocations' || activeTab === 'unallocated') {
      await loadAllocationsAndHistory()
    }
  }

  const handleImportExcel = async (e) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    setImportingExcel(true)
    setError('')
    setNotice('')
    try {
      const res = await api.importFacultyExcel(file)
      const missingMsg = res.missing_serial_numbers?.length
        ? ` Pending serial number(s) missing in workbook: ${res.missing_serial_numbers.join(', ')}.`
        : ''
      setNotice(
        `Faculty Excel processed (${res.total_rows_read} verified records): ${res.imported_count} added, ${res.updated_count} updated, ${res.skipped_count} unchanged.${missingMsg}`
      )
      await refreshAll()
    } catch (err) {
      setError(err.message || 'Failed to import faculty workbook.')
    } finally {
      setImportingExcel(false)
    }
  }

  const openAddFaculty = () => {
    setEditingFacultyId(null)
    setFacultyForm(EMPTY_FACULTY_FORM)
    setFacultyModalError('')
    setShowFacultyModal(true)
  }

  const openEditFaculty = (fac) => {
    setEditingFacultyId(fac.id)
    setFacultyForm({
      original_serial_number: String(fac.original_serial_number || ''),
      faculty_code: fac.faculty_code || '',
      name: fac.name || '',
      department: fac.department || 'CSE',
      designation: fac.designation || '',
      subjects_assigned: fac.subjects_assigned || '',
      year: fac.year || '',
      semester: fac.semester || '',
      section: fac.section || '',
      admin_responsibilities: fac.admin_responsibilities || '',
      email: fac.email || '',
      mobile: fac.mobile || '',
      status: fac.status || 'Active',
    })
    setFacultyModalError('')
    setShowFacultyModal(true)
  }

  const handleSaveFaculty = async (e) => {
    e.preventDefault()
    setFacultyModalError('')
    setError('')
    setNotice('')

    const cleanName = normalizeName(facultyForm.name)
    if (!cleanName) {
      setFacultyModalError('Faculty Name is required and cannot be empty.')
      return
    }
    if (cleanName.length < 2 || !/^[A-Za-z][A-Za-z .',()&-]{1,149}$/.test(cleanName)) {
      setFacultyModalError('Enter a valid faculty name starting with a letter (at least 2 characters).')
      return
    }

    const dupLocal = [...faculties, ...allFacultiesForSelect].find(
      (f) => f.id !== editingFacultyId && f.name.trim().toLowerCase() === cleanName.toLowerCase()
    )
    if (dupLocal) {
      setFacultyModalError(`Faculty "${cleanName}" already exists.`)
      return
    }

    const cleanCode = String(facultyForm.faculty_code || '').trim().replace(/\s+/g, '').toUpperCase()
    if (!editingFacultyId && cleanCode && !/^[A-Z0-9][A-Z0-9_-]{1,19}$/.test(cleanCode)) {
      setFacultyModalError("Faculty ID must be 2–20 characters using letters, numbers, '-' or '_'.")
      return
    }

    const cleanEmail = normalizeEmail(facultyForm.email)
    if (facultyForm.email.trim() && !EMAIL_REGEX.test(cleanEmail)) {
      setFacultyModalError('Please enter a valid Email Address.')
      return
    }

    const cleanMobile = normalizeMobile(facultyForm.mobile)
    if (facultyForm.mobile.trim() && !MOBILE_REGEX.test(cleanMobile)) {
      setFacultyModalError('Mobile number must be a valid 10-digit Indian mobile number starting with 6–9.')
      return
    }

    setSavingFaculty(true)
    try {
      const payload = {
        name: cleanName,
        department: normalizeName(facultyForm.department) || 'CSE',
        designation: facultyForm.designation.trim() || null,
        subjects_assigned: facultyForm.subjects_assigned.trim() || null,
        year: facultyForm.year.trim() || null,
        semester: facultyForm.semester.trim() || null,
        section: facultyForm.section.trim() || null,
        admin_responsibilities: facultyForm.admin_responsibilities.trim() || null,
        email: cleanEmail || null,
        mobile: cleanMobile || null,
        status: facultyForm.status,
      }
      if (!editingFacultyId && cleanCode) {
        payload.faculty_code = cleanCode
      }
      if (!editingFacultyId && facultyForm.original_serial_number.trim()) {
        payload.original_serial_number = Number(facultyForm.original_serial_number)
      }
      if (editingFacultyId) {
        await api.updateFaculty(editingFacultyId, payload)
        setNotice(`Updated faculty ${payload.name}.`)
      } else {
        await api.createFaculty(payload)
        setNotice(`Added faculty ${payload.name} successfully.`)
      }
      setShowFacultyModal(false)
      setFacultyModalError('')
      await refreshAll()
    } catch (err) {
      setFacultyModalError(err.message || 'Unable to save faculty record.')
    } finally {
      setSavingFaculty(false)
    }
  }

  const handleConfirmRemoveFaculty = async () => {
    if (!removeTarget) return
    setRemovingFaculty(true)
    setError('')
    setNotice('')
    try {
      const res = await api.deactivateFaculty(removeTarget.id, { safe_deactivate: true })
      setNotice(res.message || `Removed faculty ${removeTarget.name}.`)
      setRemoveTarget(null)
      await refreshAll()
    } catch (err) {
      setError(err.message || 'Unable to remove faculty member.')
      setRemoveTarget(null)
    } finally {
      setRemovingFaculty(false)
    }
  }

  const handleToggleStatus = async (fac) => {
    const nextStatus = fac.status === 'Active' ? 'Inactive' : 'Active'
    setError('')
    setNotice('')
    try {
      await api.updateFaculty(fac.id, { status: nextStatus })
      setNotice(`${fac.name} is now ${nextStatus}.`)
      await refreshAll()
    } catch (err) {
      setError(err.message || 'Unable to update faculty status.')
    }
  }

  const openAssignModal = (team) => {
    setAssignModalTeam(team)
    setAssignFacultyId(team.faculty_id ? String(team.faculty_id) : '')
    setAssignReason('')
  }

  const handleSaveTeamAllocation = async (e) => {
    e.preventDefault()
    if (!assignModalTeam || !assignFacultyId) return
    setAssigning(true)
    setError('')
    setNotice('')
    try {
      if (assignModalTeam.is_allocated) {
        const res = await api.reassignTeamToFaculty(assignModalTeam.team_id, {
          new_faculty_id: Number(assignFacultyId),
          reason: assignReason.trim() || null,
        })
        setNotice(res.message)
      } else {
        const res = await api.assignTeamToFaculty({
          faculty_id: Number(assignFacultyId),
          team_id: assignModalTeam.team_id,
          reason: assignReason.trim() || null,
        })
        setNotice(res.message)
      }
      setAssignModalTeam(null)
      await refreshAll()
    } catch (err) {
      setError(err.message || 'Failed to save team allocation.')
    } finally {
      setAssigning(false)
    }
  }

  const handleDownloadReport = async (key, format) => {
    setDownloadingKey(`${key}:${format}`)
    setError('')
    try {
      await api.downloadFacultyReport(key, format, {
        search: debouncedSearch.trim(),
        status: statusFilter,
        has_teams: hasTeamsFilter,
        sort_by: sortBy,
        sort_dir: sortDir,
      })
    } catch (err) {
      setError(err.message || 'Failed to download report.')
    } finally {
      setDownloadingKey('')
    }
  }

  const handleStartServer = async () => {
    setServerActionLoading(true)
    setError('')
    setNotice('')
    try {
      const res = await api.startFacultySelectionServer()
      setNotice(res.message || 'Faculty Selection Server started successfully.')
      const updated = await api.getAdminServerStatus().catch(() => null)
      if (updated) setServerStatus(updated)
    } catch (err) {
      setError(err.message || 'Failed to start Faculty Selection Server.')
    } finally {
      setServerActionLoading(false)
    }
  }

  const handleConfirmStopServer = async () => {
    setServerActionLoading(true)
    setError('')
    setNotice('')
    try {
      const res = await api.stopFacultySelectionServer()
      setNotice(res.message || 'Faculty Selection Server stopped successfully.')
      setConfirmStopServerOpen(false)
      const updated = await api.getAdminServerStatus().catch(() => null)
      if (updated) setServerStatus(updated)
    } catch (err) {
      setError(err.message || 'Failed to stop Faculty Selection Server.')
      setConfirmStopServerOpen(false)
    } finally {
      setServerActionLoading(false)
    }
  }

  const handleConfirmUnallocate = async () => {
    if (!unallocateTarget) return
    setUnallocating(true)
    setError('')
    setNotice('')
    try {
      const res = await api.unallocateTeamFromFaculty(unallocateTarget.team_id)
      setNotice(res.message || `Removed allocation for Team ${unallocateTarget.team_number}.`)
      setUnallocateTarget(null)
      await refreshAll()
    } catch (err) {
      setError(err.message || 'Failed to remove team allocation.')
      setUnallocateTarget(null)
    } finally {
      setUnallocating(false)
    }
  }

  const handleCopyAllocationReport = async (rows, totals) => {
    const lines = [
      'RGMCET — CSE | Faculty Project Team Management | AY 2026-27 | II Semester',
      'No.\tFaculty Name\t2P\t3P\t4P\tTeams\tStudents',
      ...rows.map(
        (f) =>
          `${f.original_serial_number}\t${f.name}\t${f.two_p_teams}\t${f.three_p_teams}\t${f.four_p_teams}\t${f.total_teams}\t${f.total_students}`
      ),
      `Grand total\t\t${totals.twoP}\t${totals.threeP}\t${totals.fourP}\t${totals.teams}\t${totals.students}`,
    ]
    try {
      await navigator.clipboard.writeText(lines.join('\n'))
      setNotice('Faculty allocation summary copied to clipboard.')
    } catch {
      setError('Unable to access clipboard; use Excel or PDF export instead.')
    }
  }

  const getRowCounts = (f) => {
    const draft = countDrafts[f.id]
    const twoP = draft?.two_p_teams !== undefined ? Number(draft.two_p_teams) : Number(f.two_p_teams || 0)
    const threeP = draft?.three_p_teams !== undefined ? Number(draft.three_p_teams) : Number(f.three_p_teams || 0)
    const fourP = draft?.four_p_teams !== undefined ? Number(draft.four_p_teams) : Number(f.four_p_teams || 0)
    const maxTeams = draft?.max_teams !== undefined ? Number(draft.max_teams) : Number(f.max_teams ?? 4)
    const safe2 = Number.isFinite(twoP) && twoP >= 0 ? Math.floor(twoP) : 0
    const safe3 = Number.isFinite(threeP) && threeP >= 0 ? Math.floor(threeP) : 0
    const safe4 = Number.isFinite(fourP) && fourP >= 0 ? Math.floor(fourP) : 0
    const safeMax = Number.isFinite(maxTeams) && maxTeams >= 0 ? Math.min(50, Math.floor(maxTeams)) : 4
    const allocated = Number(f.allocated_teams || 0)
    return {
      two_p_teams: safe2,
      three_p_teams: safe3,
      four_p_teams: safe4,
      max_teams: safeMax,
      allocated_teams: allocated,
      remaining_slots: Math.max(0, safeMax - allocated),
      total_teams: safe2 + safe3 + safe4,
      total_students: 2 * safe2 + 3 * safe3 + 4 * safe4,
    }
  }

  const handleCountDraftChange = (f, field, rawValue) => {
    const cap = field === 'max_teams' ? 50 : 999
    const parsed = rawValue === '' ? 0 : Math.max(0, Math.min(cap, Math.floor(Number(rawValue) || 0)))
    setCountDrafts((prev) => {
      const current = prev[f.id] || {
        two_p_teams: f.two_p_teams || 0,
        three_p_teams: f.three_p_teams || 0,
        four_p_teams: f.four_p_teams || 0,
        max_teams: f.max_teams ?? 4,
      }
      return {
        ...prev,
        [f.id]: {
          ...current,
          [field]: parsed,
        },
      }
    })
  }

  const handleSaveRowCounts = async (f) => {
    const next = getRowCounts(f)
    if (
      next.two_p_teams === (f.two_p_teams || 0) &&
      next.three_p_teams === (f.three_p_teams || 0) &&
      next.four_p_teams === (f.four_p_teams || 0) &&
      next.max_teams === (f.max_teams ?? 4)
    ) {
      return
    }
    const prevFaculties = faculties
    const prevOverview = overview
    const optimisticItem = {
      ...f,
      two_p_teams: next.two_p_teams,
      three_p_teams: next.three_p_teams,
      four_p_teams: next.four_p_teams,
      max_teams: next.max_teams,
      remaining_slots: next.remaining_slots,
      total_teams: next.total_teams,
      total_students: next.total_students,
    }

    // Optimistic UI update across both faculty table and overview workload immediately
    setFaculties((prev) => prev.map((item) => (item.id === f.id ? optimisticItem : item)))
    setOverview((prev) => {
      if (!prev || !Array.isArray(prev.faculty_workload)) return prev
      const nextWorkload = prev.faculty_workload.map((item) =>
        item.id === f.id ? optimisticItem : item
      )
      return {
        ...prev,
        faculty_workload: nextWorkload,
        assigned_faculty: nextWorkload.filter((x) => x.total_teams > 0).length,
        total_two_p_teams: nextWorkload.reduce((s, x) => s + (x.two_p_teams || 0), 0),
        total_three_p_teams: nextWorkload.reduce((s, x) => s + (x.three_p_teams || 0), 0),
        total_four_p_teams: nextWorkload.reduce((s, x) => s + (x.four_p_teams || 0), 0),
        total_allocated_teams: nextWorkload.reduce((s, x) => s + (x.total_teams || 0), 0),
        total_students_under_faculty: nextWorkload.reduce((s, x) => s + (x.total_students || 0), 0),
      }
    })
    setSavingCountId(f.id)
    setError('')
    try {
      const updated = await api.updateFacultyTeamCounts(f.id, {
        two_p_teams: next.two_p_teams,
        three_p_teams: next.three_p_teams,
        four_p_teams: next.four_p_teams,
        max_teams: next.max_teams,
      })
      setFaculties((prev) => prev.map((item) => (item.id === f.id ? updated : item)))
      setOverview((prev) => {
        if (!prev || !Array.isArray(prev.faculty_workload)) return prev
        const syncedWorkload = prev.faculty_workload.map((item) =>
          item.id === f.id ? updated : item
        )
        return { ...prev, faculty_workload: syncedWorkload }
      })
      setCountDrafts((prev) => {
        const copy = { ...prev }
        delete copy[f.id]
        return copy
      })
      setNotice(
        `Saved team counts for ${f.name}: ${updated.two_p_teams} (2P), ${updated.three_p_teams} (3P), ${updated.four_p_teams} (4P) — ${updated.total_teams} teams, ${updated.total_students} students.`
      )
    } catch (err) {
      // Roll back optimistic state on backend failure
      setFaculties(prevFaculties)
      setOverview(prevOverview)
      setError(err.message || `Failed to save team counts for ${f.name}.`)
    } finally {
      setSavingCountId(null)
    }
  }

  const handleResetAllCounts = async () => {
    setResettingCounts(true)
    setError('')
    setNotice('')
    try {
      const res = await api.resetFacultyTeamCounts()
      setCountDrafts({})
      setNotice(res.message || 'Reset all editable team counts.')
      await refreshAll()
    } catch (err) {
      setError(err.message || 'Failed to reset team counts.')
    } finally {
      setResettingCounts(false)
    }
  }

  const portalStatusVal = (
    serverStatus?.faculty_selection_status || 'RUNNING'
  ).toUpperCase()
  const portalIsRunning = portalStatusVal === 'RUNNING'
  const portalIsStopped = portalStatusVal === 'STOPPED'
  const serverBadgeClass =
    portalStatusVal === 'RUNNING'
      ? 'bg-emerald-100 text-emerald-800 border-emerald-200'
      : portalStatusVal === 'STOPPED'
      ? 'bg-red-100 text-red-800 border-red-200'
      : 'bg-amber-100 text-amber-800 border-amber-200'

  const dashFilteredFaculties = useMemo(() => {
    const q = dashFacultySearch.trim().toLowerCase()
    return [...(overview?.faculty_workload || [])]
      .sort((a, b) => a.original_serial_number - b.original_serial_number)
      .filter((f) => {
        if (dashFacultyFilter === 'assigned' && f.total_teams === 0) return false
        if (dashFacultyFilter === 'pending' && f.total_teams > 0) return false
        if (q) {
          if (
            !f.name.toLowerCase().includes(q) &&
            !(f.faculty_code || '').toLowerCase().includes(q)
          ) {
            return false
          }
        }
        return true
      })
  }, [overview?.faculty_workload, dashFacultyFilter, dashFacultySearch])

  const grandTotals = useMemo(
    () =>
      dashFilteredFaculties.reduce(
        (acc, f) => ({
          twoP: acc.twoP + (f.two_p_teams || 0),
          threeP: acc.threeP + (f.three_p_teams || 0),
          fourP: acc.fourP + (f.four_p_teams || 0),
          teams: acc.teams + (f.total_teams || 0),
          students: acc.students + (f.total_students || 0),
        }),
        { twoP: 0, threeP: 0, fourP: 0, teams: 0, students: 0 }
      ),
    [dashFilteredFaculties]
  )

  const totalDistTeams = Math.max(
    1,
    (overview?.total_two_p_teams || 0) +
      (overview?.total_three_p_teams || 0) +
      (overview?.total_four_p_teams || 0)
  )

  return (
    <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8 space-y-6">
      {/* Header matching RGMCET — CSE Reference */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs font-extrabold uppercase tracking-wider text-[#FF6600]">
            RGMCET — CSE • AY 2026–27 | II Semester
          </p>
          <div className="flex flex-wrap items-center gap-2.5 mt-0.5">
            <h1 className="text-2xl font-extrabold text-[#010D47]">
              Faculty Management Portal
            </h1>
            {overview && (
              <span className="inline-flex items-center gap-1.5 rounded-full bg-[#010D47] px-3 py-1 text-xs font-bold text-[#00FFFF]">
                Total Faculty: {overview.total_faculty}
                <span className="text-white/60">•</span>
                <span className="text-emerald-300">Active: {overview.active_faculty}</span>
              </span>
            )}
          </div>
          <p className="text-sm text-slate-500 mt-0.5">
            Faculty Project Team Management — manually allocate registered student teams, manage faculty members, and control Student Portal access.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <input
            ref={fileInputRef}
            type="file"
            accept=".xlsx,.xlsm"
            onChange={handleImportExcel}
            className="hidden"
          />
          <button
            type="button"
            disabled={importingExcel}
            onClick={() => fileInputRef.current?.click()}
            className="btn-secondary py-2 px-4 text-xs sm:text-sm"
          >
            <Upload className="h-4 w-4 text-[#00FFFF]" />
            {importingExcel ? 'Importing Excel...' : 'Import Faculty Excel'}
          </button>
          <button
            type="button"
            onClick={openAddFaculty}
            className="btn-primary py-2 px-4 text-xs sm:text-sm"
          >
            <Plus className="h-4 w-4" />
            Add Faculty
          </button>
        </div>
      </div>

      {/* Pending Verification Notice */}
      {overview && overview.total_faculty === 0 && (
        <AlertBanner type="warning" title="Faculty Workbook Not Imported Yet">
          No faculty records have been imported yet. Click <strong>Import Faculty Excel</strong> and upload{' '}
          <code>AY 2026-27 - II Semester - CSE - Subject Allocation_v2.xlsx</code> to import the verified faculty records in exact serial order.
        </AlertBanner>
      )}
      {overview?.missing_serial_numbers?.length > 0 && (
        <div className="flex items-start gap-2.5 rounded-2xl border border-amber-300 bg-amber-50 px-4 py-3 text-xs sm:text-sm text-amber-900">
          <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5 text-amber-600" />
          <span>
            <strong>Pending Verification:</strong> Original serial number gap(s) detected in faculty master list:{' '}
            <strong>{overview.missing_serial_numbers.join(', ')}</strong>. Missing entries are preserved without fabrication and existing serial numbers remain intact.
          </span>
        </div>
      )}

      {notice && <AlertBanner type="success">{notice}</AlertBanner>}
      {error && <AlertBanner type="error">{error}</AlertBanner>}

      {/* Persistent Faculty Selection Server Control */}
      <div className="portal-card p-4 sm:p-5">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex items-start gap-3">
            <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-[#010D47] text-[#00FFFF]">
              <Server className="h-5 w-5" />
            </div>
            <div className="space-y-1 min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-sm sm:text-base font-bold text-[#010D47]">
                  Faculty Selection Server Management
                </h2>
                <span
                  className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-extrabold ${serverBadgeClass}`}
                >
                  <span
                    className={`h-2 w-2 rounded-full ${
                      portalStatusVal === 'RUNNING'
                        ? 'bg-emerald-600'
                        : portalStatusVal === 'STOPPED'
                        ? 'bg-red-600'
                        : 'bg-amber-500 animate-pulse'
                    }`}
                  />
                  {portalStatusVal}
                </span>
              </div>
              <p className="text-xs text-slate-600">
                {serverStatus?.faculty_message ||
                  'Control Faculty Selection, team allocation, and editable team count availability independently from the Team Selection Server.'}
              </p>
              <div className="flex flex-wrap gap-x-5 gap-y-1 text-[11px] text-slate-500 pt-0.5">
                <span>
                  Last Started:{' '}
                  <strong className="text-[#010D47]">
                    {serverStatus?.faculty_last_started_at
                      ? new Date(serverStatus.faculty_last_started_at).toLocaleString()
                      : 'Not yet recorded'}
                  </strong>
                </span>
                <span>
                  Last Stopped:{' '}
                  <strong className="text-[#010D47]">
                    {serverStatus?.faculty_last_stopped_at
                      ? new Date(serverStatus.faculty_last_stopped_at).toLocaleString()
                      : 'Not yet recorded'}
                  </strong>
                </span>
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5 shrink-0">
            <button
              type="button"
              disabled={serverActionLoading || portalIsRunning}
              onClick={handleStartServer}
              className="inline-flex min-h-[44px] items-center justify-center gap-2 rounded-xl bg-emerald-600 px-4 py-2 text-xs sm:text-sm font-bold text-white shadow-xs transition hover:bg-emerald-700 disabled:opacity-45 disabled:cursor-not-allowed cursor-pointer"
            >
              <Play className="h-4 w-4" />
              Start Server
            </button>
            <button
              type="button"
              disabled={serverActionLoading || portalIsStopped}
              onClick={() => setConfirmStopServerOpen(true)}
              className="inline-flex min-h-[44px] items-center justify-center gap-2 rounded-xl bg-red-600 px-4 py-2 text-xs sm:text-sm font-bold text-white shadow-xs transition hover:bg-red-700 disabled:opacity-45 disabled:cursor-not-allowed cursor-pointer"
            >
              <Square className="h-4 w-4" />
              Stop Server
            </button>
          </div>
        </div>
      </div>

      {portalIsStopped && (
        <AlertBanner type="warning">
          Faculty Selection Server is currently STOPPED. Faculty selection, team allocation, and editable team count updates are disabled until the server is started.
        </AlertBanner>
      )}

      {/* Section Navigation Pills */}
      <div className="overflow-x-auto pb-1">
        <div className="inline-flex min-w-full sm:min-w-0 gap-2 rounded-2xl border border-slate-200 bg-white p-1.5 shadow-xs">
          {TABS.map((tab) => {
            const Icon = tab.icon
            const active = activeTab === tab.key
            return (
              <button
                key={tab.key}
                type="button"
                onClick={() => setActiveTab(tab.key)}
                className={`inline-flex items-center gap-2 whitespace-nowrap rounded-xl px-3.5 py-2 text-xs sm:text-sm font-bold transition cursor-pointer ${
                  active
                    ? 'bg-[#010D47] text-[#00FFFF] shadow-xs'
                    : 'text-slate-600 hover:bg-[#F5F7FC] hover:text-[#010D47]'
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{tab.label}</span>
              </button>
            )
          })}
        </div>
      </div>

      {/* SECTION 1: FACULTY DASHBOARD (Matches RGMCET — CSE Reference) */}
      {activeTab === 'dashboard' && loading && !overview && (
        <FacultyDashboardSkeleton />
      )}
      {activeTab === 'dashboard' && overview && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {[
              {
                label: 'Total Faculty',
                val: overview.total_faculty,
                sub: `${overview.active_faculty} active • ${overview.inactive_faculty} inactive`,
                tone: 'bg-[#010D47] text-[#00FFFF]',
                icon: GraduationCap,
              },
              {
                label: 'Assigned Faculty',
                val:
                  overview.assigned_faculty ??
                  overview.faculty_workload.filter((f) => f.total_teams > 0).length,
                sub: `${overview.faculty_without_teams.length} pending allocation`,
                tone: 'bg-emerald-100 text-emerald-700',
                icon: UserCheck,
              },
              {
                label: 'Total Teams',
                val: overview.total_allocated_teams,
                sub: `${overview.unallocated_teams} unallocated of ${
                  overview.total_registered_teams ??
                  overview.total_allocated_teams + overview.unallocated_teams
                } registered`,
                tone: 'bg-cyan-100 text-[#010D47]',
                icon: Layers,
              },
              {
                label: 'Total Students',
                val: overview.total_students_under_faculty,
                sub: 'Across allocated teams',
                tone: 'bg-[#FF6600]/15 text-[#FF6600]',
                icon: Users,
              },
            ].map((card) => {
              const Icon = card.icon
              return (
                <div key={card.label} className="portal-card p-4 flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <p className="text-[11px] font-bold uppercase tracking-wide text-slate-500 truncate">
                      {card.label}
                    </p>
                    <p className="mt-1 text-2xl font-black text-[#010D47]">{card.val}</p>
                    <p className="mt-0.5 text-[11px] text-slate-500 truncate">{card.sub}</p>
                  </div>
                  <div className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${card.tone}`}>
                    <Icon className="h-5 w-5" />
                  </div>
                </div>
              )
            })}
          </div>

          {/* Team Distribution Horizontal Progress Bars (2P / 3P / 4P Teams) */}
          <div className="portal-card p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-base font-bold text-[#010D47]">
                Team distribution
              </h2>
              <button
                type="button"
                onClick={() => setActiveTab('allocations')}
                className="text-xs font-bold text-[#FF6600] hover:underline cursor-pointer"
              >
                Allocate Teams Manually →
              </button>
            </div>
            <div className="space-y-3">
              {[
                { label: '2P Teams', count: overview.total_two_p_teams, color: 'bg-[#010D47]' },
                { label: '3P Teams', count: overview.total_three_p_teams, color: 'bg-[#FF6600]' },
                { label: '4P Teams', count: overview.total_four_p_teams, color: 'bg-emerald-600' },
              ].map((row) => (
                <div key={row.label} className="flex items-center gap-3 text-xs font-semibold">
                  <span className="w-20 shrink-0 text-[#010D47]">{row.label}</span>
                  <div className="flex-1 h-3 rounded-full bg-[#F5F7FC] border border-slate-200 overflow-hidden">
                    <div
                      className={`h-full rounded-full transition-all ${row.color}`}
                      style={{
                        width: `${
                          row.count > 0 ? Math.max(4, Math.round((row.count / totalDistTeams) * 100)) : 0
                        }%`,
                      }}
                    />
                  </div>
                  <span className="w-8 text-right font-extrabold text-[#010D47]">
                    {row.count}
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* Faculty-wise Allocation Table (Matches Reference Layout) */}
          <div className="portal-card p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-bold text-[#010D47]">
                  Faculty-wise allocation
                </h2>
                <p className="text-xs text-slate-500">
                  Live totals calculated directly from manual PostgreSQL team allocations.
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={handleResetAllCounts}
                  disabled={resettingCounts}
                  className="btn-outline py-1.5 px-3 text-xs"
                >
                  {resettingCounts ? 'Resetting...' : 'Reset counts'}
                </button>
                <button
                  type="button"
                  onClick={() => handleCopyAllocationReport(dashFilteredFaculties, grandTotals)}
                  className="btn-outline py-1.5 px-3 text-xs"
                >
                  <Copy className="h-3.5 w-3.5" />
                  Copy allocation report
                </button>
                <button
                  type="button"
                  onClick={() => setActiveTab('allocations')}
                  className="btn-secondary py-1.5 px-3 text-xs"
                >
                  <ArrowRightLeft className="h-3.5 w-3.5 text-[#00FFFF]" />
                  Assign Teams
                </button>
                <button
                  type="button"
                  onClick={openAddFaculty}
                  className="btn-primary py-1.5 px-3 text-xs"
                >
                  <Plus className="h-3.5 w-3.5" />
                  Add Faculty
                </button>
              </div>
            </div>

            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="relative flex-1">
                <Search className="h-4 w-4 text-slate-400 absolute left-3.5 top-3" />
                <input
                  type="text"
                  value={dashFacultySearch}
                  onChange={(e) => setDashFacultySearch(e.target.value)}
                  placeholder="Search faculty name..."
                  className="w-full rounded-xl border border-slate-300 pl-10 pr-3 py-2 text-sm text-[#010D47]"
                />
              </div>
              <div className="inline-flex rounded-xl border border-slate-200 bg-[#F5F7FC] p-1 gap-1">
                {[
                  { key: 'all', label: `All faculty (${overview.total_faculty})` },
                  {
                    key: 'assigned',
                    label: `Assigned (${
                      overview.assigned_faculty ??
                      overview.faculty_workload.filter((f) => f.total_teams > 0).length
                    })`,
                  },
                  { key: 'pending', label: `Pending (${overview.faculty_without_teams.length})` },
                ].map((pill) => (
                  <button
                    key={pill.key}
                    type="button"
                    onClick={() => setDashFacultyFilter(pill.key)}
                    className={`rounded-lg px-3 py-1.5 text-xs font-bold transition cursor-pointer ${
                      dashFacultyFilter === pill.key
                        ? 'bg-[#010D47] text-[#00FFFF] shadow-xs'
                        : 'text-slate-600 hover:text-[#010D47]'
                    }`}
                  >
                    {pill.label}
                  </button>
                ))}
              </div>
            </div>

            {dashFilteredFaculties.length === 0 ? (
              <p className="py-8 text-center text-sm text-slate-500">
                No faculty members match the current filter.
              </p>
            ) : (
              <>
                {/* Mobile Cards */}
                <div className="md:hidden space-y-2.5">
                  {dashFilteredFaculties.map((f) => {
                    const rowCounts = getRowCounts(f)
                    const isSaving = savingCountId === f.id
                    return (
                      <div key={f.id} className="rounded-xl border border-slate-200 bg-[#F5F7FC] p-3.5 space-y-2">
                        <div className="flex items-start justify-between gap-2">
                          <div className="min-w-0">
                            <p className="text-[11px] font-mono font-bold text-slate-500">
                              No. {f.original_serial_number} • {f.faculty_code}
                            </p>
                            <Link
                              to={`/admin/faculty/${f.id}`}
                              className="text-sm font-bold text-[#010D47] hover:text-[#FF6600] break-words"
                            >
                              {f.name}
                            </Link>
                          </div>
                          <span
                            className={`shrink-0 rounded-full px-2 py-0.5 text-[10px] font-bold ${
                              f.status === 'Active'
                                ? 'bg-emerald-100 text-emerald-800'
                                : 'bg-slate-200 text-slate-700'
                            }`}
                          >
                            {f.status}
                          </span>
                        </div>
                        <div className="grid grid-cols-5 gap-1.5 text-center rounded-lg bg-white p-2 border border-slate-200 text-xs items-center">
                          <div>
                            <div className="text-[10px] text-slate-400">2P</div>
                            <input
                              type="number"
                              min={0}
                              max={999}
                              value={rowCounts.two_p_teams}
                              disabled={isSaving}
                              onChange={(e) => handleCountDraftChange(f, 'two_p_teams', e.target.value)}
                              onBlur={() => handleSaveRowCounts(f)}
                              className="mt-0.5 w-full rounded border border-slate-300 py-0.5 text-center text-xs font-bold text-[#010D47]"
                            />
                          </div>
                          <div>
                            <div className="text-[10px] text-slate-400">3P</div>
                            <input
                              type="number"
                              min={0}
                              max={999}
                              value={rowCounts.three_p_teams}
                              disabled={isSaving}
                              onChange={(e) => handleCountDraftChange(f, 'three_p_teams', e.target.value)}
                              onBlur={() => handleSaveRowCounts(f)}
                              className="mt-0.5 w-full rounded border border-slate-300 py-0.5 text-center text-xs font-bold text-[#010D47]"
                            />
                          </div>
                          <div>
                            <div className="text-[10px] text-slate-400">4P</div>
                            <input
                              type="number"
                              min={0}
                              max={999}
                              value={rowCounts.four_p_teams}
                              disabled={isSaving}
                              onChange={(e) => handleCountDraftChange(f, 'four_p_teams', e.target.value)}
                              onBlur={() => handleSaveRowCounts(f)}
                              className="mt-0.5 w-full rounded border border-slate-300 py-0.5 text-center text-xs font-bold text-[#010D47]"
                            />
                          </div>
                          <div>
                            <div className="text-[10px] text-slate-400">Teams</div>
                            <div className="font-extrabold text-[#010D47]">{rowCounts.total_teams}</div>
                          </div>
                          <div>
                            <div className="text-[10px] text-slate-400">Students</div>
                            <div className="font-extrabold text-[#FF6600]">{rowCounts.total_students}</div>
                          </div>
                        </div>
                        <div className="flex flex-wrap gap-2">
                          <Link to={`/admin/faculty/${f.id}`} className="btn-secondary py-1.5 px-3 text-xs">
                            View Teams
                          </Link>
                          <button type="button" onClick={() => openEditFaculty(f)} className="btn-outline py-1.5 px-3 text-xs">
                            Edit
                          </button>
                          <button
                            type="button"
                            onClick={() => setRemoveTarget(f)}
                            className="inline-flex items-center gap-1 rounded-xl border border-red-200 bg-red-50 px-3 py-1.5 text-xs font-bold text-red-700 hover:bg-red-100"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                            Remove
                          </button>
                        </div>
                      </div>
                    )
                  })}
                  <div className="rounded-xl border border-[#010D47]/20 bg-[#010D47] p-3 text-white flex items-center justify-between text-xs font-bold">
                    <span>Grand total</span>
                    <span>
                      2P: {grandTotals.twoP} • 3P: {grandTotals.threeP} • 4P: {grandTotals.fourP} • Teams: {grandTotals.teams} • Students: {grandTotals.students}
                    </span>
                  </div>
                </div>

                {/* Desktop Table */}
                <div className="hidden md:block max-h-[540px] overflow-auto rounded-xl border border-slate-200">
                  <table className="min-w-full divide-y divide-slate-200 text-xs sm:text-sm">
                    <thead className="bg-[#010D47] text-white sticky top-0 z-10">
                      <tr className="text-left text-xs font-bold uppercase tracking-wider">
                        <th className="px-3 py-2.5">No.</th>
                        <th className="px-3 py-2.5">Faculty name</th>
                        <th className="px-3 py-2.5 text-center">2P</th>
                        <th className="px-3 py-2.5 text-center">3P</th>
                        <th className="px-3 py-2.5 text-center">4P</th>
                        <th className="px-3 py-2.5 text-center">Teams</th>
                        <th className="px-3 py-2.5 text-center">Students</th>
                        <th className="px-3 py-2.5">Status</th>
                        <th className="px-3 py-2.5 text-right">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 bg-white">
                      {dashFilteredFaculties.map((f) => {
                        const rowCounts = getRowCounts(f)
                        const isSaving = savingCountId === f.id
                        return (
                          <tr key={f.id} className="hover:bg-slate-50/70">
                            <td className="px-3 py-2.5 font-bold text-[#010D47]">
                              {f.original_serial_number}
                            </td>
                            <td className="px-3 py-2.5">
                              <Link
                                to={`/admin/faculty/${f.id}`}
                                className="font-bold text-slate-900 hover:text-[#FF6600]"
                              >
                                {f.name}
                              </Link>
                              <div className="text-[11px] font-mono text-slate-400">
                                {f.faculty_code}
                                {f.email ? ` • ${f.email}` : ''}
                              </div>
                            </td>
                            <td className="px-2 py-2 text-center">
                              <input
                                type="number"
                                min={0}
                                max={999}
                                aria-label={`2P teams for ${f.name}`}
                                value={rowCounts.two_p_teams}
                                disabled={isSaving}
                                onChange={(e) => handleCountDraftChange(f, 'two_p_teams', e.target.value)}
                                onBlur={() => handleSaveRowCounts(f)}
                                onKeyDown={(e) => {
                                  if (e.key === 'Enter') e.currentTarget.blur()
                                }}
                                className="w-16 rounded-lg border border-slate-300 bg-white px-2 py-1 text-center text-xs font-bold text-[#010D47] focus:border-[#010D47] focus:outline-none"
                              />
                            </td>
                            <td className="px-2 py-2 text-center">
                              <input
                                type="number"
                                min={0}
                                max={999}
                                aria-label={`3P teams for ${f.name}`}
                                value={rowCounts.three_p_teams}
                                disabled={isSaving}
                                onChange={(e) => handleCountDraftChange(f, 'three_p_teams', e.target.value)}
                                onBlur={() => handleSaveRowCounts(f)}
                                onKeyDown={(e) => {
                                  if (e.key === 'Enter') e.currentTarget.blur()
                                }}
                                className="w-16 rounded-lg border border-slate-300 bg-white px-2 py-1 text-center text-xs font-bold text-[#010D47] focus:border-[#010D47] focus:outline-none"
                              />
                            </td>
                            <td className="px-2 py-2 text-center">
                              <input
                                type="number"
                                min={0}
                                max={999}
                                aria-label={`4P teams for ${f.name}`}
                                value={rowCounts.four_p_teams}
                                disabled={isSaving}
                                onChange={(e) => handleCountDraftChange(f, 'four_p_teams', e.target.value)}
                                onBlur={() => handleSaveRowCounts(f)}
                                onKeyDown={(e) => {
                                  if (e.key === 'Enter') e.currentTarget.blur()
                                }}
                                className="w-16 rounded-lg border border-slate-300 bg-white px-2 py-1 text-center text-xs font-bold text-[#010D47] focus:border-[#010D47] focus:outline-none"
                              />
                            </td>
                            <td className="px-3 py-2.5 text-center font-extrabold text-[#010D47]">
                              {rowCounts.total_teams}
                            </td>
                            <td className="px-3 py-2.5 text-center font-extrabold text-[#FF6600]">
                              {rowCounts.total_students}
                            </td>
                            <td className="px-3 py-2.5">
                              <span
                                className={`inline-flex rounded-full px-2 py-0.5 text-[11px] font-bold ${
                                  f.status === 'Active'
                                    ? 'bg-emerald-100 text-emerald-800'
                                    : 'bg-slate-200 text-slate-700'
                                }`}
                              >
                                {f.status}
                              </span>
                            </td>
                            <td className="px-3 py-2.5 text-right whitespace-nowrap">
                              <div className="inline-flex items-center gap-1.5">
                                <Link
                                  to={`/admin/faculty/${f.id}`}
                                  className="btn-secondary py-1 px-2.5 text-xs"
                                >
                                  <Eye className="h-3.5 w-3.5 text-[#00FFFF]" />
                                  View
                                </Link>
                                <button
                                  type="button"
                                  onClick={() => openEditFaculty(f)}
                                  className="btn-outline py-1 px-2 text-xs"
                                >
                                  Edit
                                </button>
                                <button
                                  type="button"
                                  onClick={() => setRemoveTarget(f)}
                                  className="inline-flex items-center gap-1 rounded-lg border border-red-200 bg-red-50 px-2.5 py-1 text-xs font-bold text-red-700 hover:bg-red-100 transition cursor-pointer"
                                >
                                  <Trash2 className="h-3.5 w-3.5" />
                                  Remove
                                </button>
                              </div>
                            </td>
                          </tr>
                        )
                      })}
                    </tbody>
                    <tfoot className="bg-[#F5F7FC] border-t-2 border-[#010D47]/20 sticky bottom-0 font-extrabold text-[#010D47]">
                      <tr>
                        <td className="px-3 py-3" colSpan={2}>
                          Grand total
                        </td>
                        <td className="px-3 py-3 text-center">{grandTotals.twoP}</td>
                        <td className="px-3 py-3 text-center">{grandTotals.threeP}</td>
                        <td className="px-3 py-3 text-center">{grandTotals.fourP}</td>
                        <td className="px-3 py-3 text-center">{grandTotals.teams}</td>
                        <td className="px-3 py-3 text-center text-[#FF6600]">
                          {grandTotals.students}
                        </td>
                        <td colSpan={2} />
                      </tr>
                    </tfoot>
                  </table>
                </div>
              </>
            )}
          </div>
        </div>
      )}

      {/* Search / Filter Bar for Master List & Team Allocation */}
      {(activeTab === 'master' || activeTab === 'allocations') && (
        <div className="portal-card grid grid-cols-1 gap-3 p-4 sm:grid-cols-2 lg:grid-cols-5">
          <div className="relative lg:col-span-2">
            <Search className="h-4 w-4 text-slate-400 absolute left-3.5 top-3" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search faculty by name, ID, subject, or section..."
              className="w-full rounded-xl border border-slate-300 pl-10 pr-3 py-2 text-sm text-[#010D47]"
            />
          </div>

          <select
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value)
              setPage(1)
            }}
            className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
          >
            <option value="">All Statuses</option>
            <option value="Active">Active Only</option>
            <option value="Inactive">Inactive Only</option>
          </select>

          <select
            value={hasTeamsFilter}
            onChange={(e) => {
              setHasTeamsFilter(e.target.value)
              setPage(1)
            }}
            className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
          >
            <option value="">All Allocation States</option>
            <option value="with_teams">With Assigned Teams</option>
            <option value="without_teams">Without Assigned Teams</option>
          </select>

          <select
            value={`${sortBy}:${sortDir}`}
            onChange={(e) => {
              const [sb, sd] = e.target.value.split(':')
              setSortBy(sb)
              setSortDir(sd)
              setPage(1)
            }}
            className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
          >
            <option value="serial:asc">Sort: S.No (Original)</option>
            <option value="total_teams:desc">Sort: Most Teams</option>
            <option value="total_students:desc">Sort: Most Students</option>
            <option value="name:asc">Sort: Name (A–Z)</option>
          </select>
        </div>
      )}

      {/* SECTION 2: FACULTY MASTER LIST */}
      {activeTab === 'master' && (
        loading ? (
          <TableSkeleton rows={8} cols={7} />
        ) : (
          <div className="space-y-4">
            <div className="md:hidden space-y-3">
              {faculties.map((f) => (
                <div key={f.id} className="portal-card p-4 space-y-2">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="text-xs font-mono font-bold text-slate-500">
                        S.No {f.original_serial_number} • {f.faculty_code}
                      </p>
                      <h3 className="text-sm font-bold text-[#010D47]">{f.name}</h3>
                    </div>
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                        f.status === 'Active'
                          ? 'bg-emerald-100 text-emerald-800'
                          : 'bg-slate-200 text-slate-700'
                      }`}
                    >
                      {f.status}
                    </span>
                  </div>
                  <p className="text-xs text-slate-600">
                    {f.department} {f.designation ? `• ${f.designation}` : ''} {f.section ? `• Sec ${f.section}` : ''}
                  </p>
                  <div className="flex flex-wrap gap-2 pt-1">
                    <Link to={`/admin/faculty/${f.id}`} className="btn-secondary py-1.5 px-3 text-xs">
                      Details
                    </Link>
                    <button type="button" onClick={() => openEditFaculty(f)} className="btn-outline py-1.5 px-3 text-xs">
                      Edit
                    </button>
                    <button type="button" onClick={() => handleToggleStatus(f)} className="btn-outline py-1.5 px-3 text-xs">
                      {f.status === 'Active' ? 'Deactivate' : 'Activate'}
                    </button>
                    <button
                      type="button"
                      onClick={() => setRemoveTarget(f)}
                      className="inline-flex items-center gap-1 rounded-xl border border-red-200 bg-red-50 px-3 py-1.5 text-xs font-bold text-red-700 hover:bg-red-100 transition cursor-pointer"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                      Remove
                    </button>
                  </div>
                </div>
              ))}
            </div>

            <div className="hidden md:block overflow-x-auto rounded-2xl border border-slate-200 bg-white shadow-sm">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-[#010D47] text-white">
                  <tr className="text-left text-xs font-bold uppercase tracking-wider">
                    <th className="px-3 py-3">S.No</th>
                    <th className="px-3 py-3">Faculty ID</th>
                    <th className="px-3 py-3">Faculty Name</th>
                    <th className="px-3 py-3">Dept / Designation</th>
                    <th className="px-3 py-3">Contact</th>
                    <th className="px-3 py-3">Status</th>
                    <th className="px-3 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200">
                  {faculties.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="px-4 py-8 text-center text-sm text-slate-500">
                        No faculty records match the current filters.
                      </td>
                    </tr>
                  ) : (
                    faculties.map((f) => (
                      <tr key={f.id} className="hover:bg-slate-50/70">
                        <td className="px-3 py-3 font-bold text-[#010D47]">{f.original_serial_number}</td>
                        <td className="px-3 py-3 font-mono text-xs font-bold text-[#010D47]">{f.faculty_code}</td>
                        <td className="px-3 py-3 font-bold text-slate-900">
                          <Link to={`/admin/faculty/${f.id}`} className="hover:text-[#FF6600]">
                            {f.name}
                          </Link>
                        </td>
                        <td className="px-3 py-3 text-xs text-slate-600">
                          <div className="font-semibold text-[#010D47]">{f.department}</div>
                          <div>{f.designation || '—'}</div>
                        </td>
                        <td className="px-3 py-3 text-xs text-slate-600">
                          <div>{f.email || '—'}</div>
                          <div className="font-mono">{f.mobile || '—'}</div>
                        </td>
                        <td className="px-3 py-3">
                          <span
                            className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-bold ${
                              f.status === 'Active'
                                ? 'bg-emerald-100 text-emerald-800'
                                : 'bg-slate-200 text-slate-700'
                            }`}
                          >
                            {f.status}
                          </span>
                        </td>
                        <td className="px-3 py-3 text-right">
                          <div className="inline-flex items-center gap-1.5">
                            <Link to={`/admin/faculty/${f.id}`} className="btn-secondary py-1.5 px-2.5 text-xs">
                              <Eye className="h-3.5 w-3.5 text-[#00FFFF]" />
                              View
                            </Link>
                            <button type="button" onClick={() => openEditFaculty(f)} className="btn-outline py-1.5 px-2.5 text-xs">
                              Edit
                            </button>
                            <button type="button" onClick={() => handleToggleStatus(f)} className="btn-outline py-1.5 px-2.5 text-xs">
                              {f.status === 'Active' ? 'Deactivate' : 'Activate'}
                            </button>
                            <button
                              type="button"
                              onClick={() => setRemoveTarget(f)}
                              className="inline-flex items-center gap-1 rounded-xl border border-red-200 bg-red-50 px-2.5 py-1.5 text-xs font-bold text-red-700 hover:bg-red-100 transition cursor-pointer"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                              Remove
                            </button>
                          </div>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )
      )}

      {/* SECTION 4: FACULTY-WISE TEAM ALLOCATION + TEAM ASSIGNMENT */}
      {activeTab === 'allocations' && (
        <div className="space-y-6">
          {/* Exact Required Columns: S.No | Faculty Name | Editable 2P/3P/4P Teams | Total Teams | Total Students | Actions */}
          <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white shadow-sm">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-[#010D47] text-white">
                <tr className="text-left text-xs font-bold uppercase tracking-wider">
                  <th className="px-3 py-3">S.No</th>
                  <th className="px-3 py-3">Faculty Name</th>
                  <th className="px-3 py-3 text-center">2P Teams</th>
                  <th className="px-3 py-3 text-center">3P Teams</th>
                  <th className="px-3 py-3 text-center">4P Teams</th>
                  <th className="px-3 py-3 text-center">Max Capacity</th>
                  <th className="px-3 py-3 text-center">Allocated</th>
                  <th className="px-3 py-3 text-center">Remaining</th>
                  <th className="px-3 py-3 text-center">Total Teams</th>
                  <th className="px-3 py-3 text-center">Total Students</th>
                  <th className="px-3 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200">
                {faculties.map((f) => {
                  const rowCounts = getRowCounts(f)
                  const isSaving = savingCountId === f.id
                  return (
                    <tr key={f.id} className="hover:bg-slate-50/70">
                      <td className="px-3 py-3 font-bold text-[#010D47]">{f.original_serial_number}</td>
                      <td className="px-3 py-3 font-bold text-slate-900">
                        <Link to={`/admin/faculty/${f.id}`} className="hover:text-[#FF6600]">
                          {f.name}
                        </Link>
                      </td>
                      <td className="px-2 py-2 text-center">
                        <input
                          type="number"
                          min={0}
                          max={999}
                          aria-label={`2P teams for ${f.name}`}
                          value={rowCounts.two_p_teams}
                          disabled={isSaving}
                          onChange={(e) => handleCountDraftChange(f, 'two_p_teams', e.target.value)}
                          onBlur={() => handleSaveRowCounts(f)}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter') e.currentTarget.blur()
                          }}
                          className="w-16 rounded-lg border border-slate-300 bg-white px-2 py-1 text-center text-xs font-bold text-[#010D47] focus:border-[#010D47] focus:outline-none"
                        />
                      </td>
                      <td className="px-2 py-2 text-center">
                        <input
                          type="number"
                          min={0}
                          max={999}
                          aria-label={`3P teams for ${f.name}`}
                          value={rowCounts.three_p_teams}
                          disabled={isSaving}
                          onChange={(e) => handleCountDraftChange(f, 'three_p_teams', e.target.value)}
                          onBlur={() => handleSaveRowCounts(f)}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter') e.currentTarget.blur()
                          }}
                          className="w-16 rounded-lg border border-slate-300 bg-white px-2 py-1 text-center text-xs font-bold text-[#010D47] focus:border-[#010D47] focus:outline-none"
                        />
                      </td>
                      <td className="px-2 py-2 text-center">
                        <input
                          type="number"
                          min={0}
                          max={999}
                          aria-label={`4P teams for ${f.name}`}
                          value={rowCounts.four_p_teams}
                          disabled={isSaving}
                          onChange={(e) => handleCountDraftChange(f, 'four_p_teams', e.target.value)}
                          onBlur={() => handleSaveRowCounts(f)}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter') e.currentTarget.blur()
                          }}
                          className="w-16 rounded-lg border border-slate-300 bg-white px-2 py-1 text-center text-xs font-bold text-[#010D47] focus:border-[#010D47] focus:outline-none"
                        />
                      </td>
                      <td className="px-2 py-2 text-center">
                        <input
                          type="number"
                          min={0}
                          max={50}
                          aria-label={`Max teams for ${f.name}`}
                          value={rowCounts.max_teams}
                          disabled={isSaving}
                          onChange={(e) => handleCountDraftChange(f, 'max_teams', e.target.value)}
                          onBlur={() => handleSaveRowCounts(f)}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter') e.currentTarget.blur()
                          }}
                          className="w-16 rounded-lg border border-slate-300 bg-white px-2 py-1 text-center text-xs font-bold text-[#010D47] focus:border-[#010D47] focus:outline-none"
                        />
                      </td>
                      <td className="px-3 py-3 text-center font-bold text-[#010D47]">
                        {rowCounts.allocated_teams}
                      </td>
                      <td className="px-3 py-3 text-center">
                        <span
                          className={`inline-flex rounded-full px-2 py-0.5 text-xs font-extrabold ${
                            rowCounts.remaining_slots === 0
                              ? 'bg-red-100 text-red-700'
                              : 'bg-emerald-100 text-emerald-800'
                          }`}
                        >
                          {rowCounts.remaining_slots === 0
                            ? 'Full (0)'
                            : rowCounts.remaining_slots}
                        </span>
                      </td>
                      <td className="px-3 py-3 text-center font-extrabold text-[#010D47]">
                        {rowCounts.total_teams}
                      </td>
                      <td className="px-3 py-3 text-center font-extrabold text-[#FF6600]">
                        {rowCounts.total_students}
                      </td>
                      <td className="px-3 py-3 text-right">
                        <Link to={`/admin/faculty/${f.id}`} className="btn-secondary py-1.5 px-3 text-xs">
                          <Eye className="h-3.5 w-3.5 text-[#00FFFF]" />
                          View Details
                        </Link>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>

          {/* Registered Teams Allocation & Reassignment Table */}
          <div className="portal-card p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-base font-bold text-[#010D47]">
                Registered Teams – Assign or Reassign Faculty
              </h2>
              <div className="flex flex-wrap gap-2">
                <input
                  type="text"
                  value={teamSearch}
                  onChange={(e) => setTeamSearch(e.target.value)}
                  placeholder="Search Team ID / Reg.No..."
                  className="rounded-xl border border-slate-300 px-3 py-1.5 text-xs sm:text-sm"
                />
                <select
                  value={allocStatusFilter}
                  onChange={(e) => {
                    setAllocStatusFilter(e.target.value)
                    setAllocPage(1)
                  }}
                  className="rounded-xl border border-slate-300 px-3 py-1.5 text-xs sm:text-sm"
                >
                  <option value="">All Allocation Statuses</option>
                  <option value="allocated">Allocated Only</option>
                  <option value="unallocated">Unallocated Only</option>
                </select>
                <select
                  value={teamSizeFilter}
                  onChange={(e) => {
                    setTeamSizeFilter(e.target.value)
                    setAllocPage(1)
                  }}
                  className="rounded-xl border border-slate-300 px-3 py-1.5 text-xs sm:text-sm"
                >
                  <option value="">All Sizes (2P/3P/4P)</option>
                  <option value="2">2P Teams</option>
                  <option value="3">3P Teams</option>
                  <option value="4">4P Teams</option>
                </select>
                <select
                  value={allocFacultyFilter}
                  onChange={(e) => {
                    setAllocFacultyFilter(e.target.value)
                    setAllocPage(1)
                  }}
                  className="rounded-xl border border-slate-300 px-3 py-1.5 text-xs sm:text-sm max-w-[220px]"
                >
                  <option value="">Filter by Faculty</option>
                  {allFacultiesForSelect.map((f) => (
                    <option key={f.id} value={f.id}>
                      #{f.original_serial_number} {f.name}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="overflow-x-auto rounded-xl border border-slate-200">
              <table className="min-w-full divide-y divide-slate-200 text-xs sm:text-sm">
                <thead className="bg-slate-100 text-[#010D47] font-bold uppercase text-xs">
                  <tr>
                    <th className="px-3 py-2.5 text-left">Team ID</th>
                    <th className="px-3 py-2.5 text-left">Size</th>
                    <th className="px-3 py-2.5 text-left">Leader &amp; Members</th>
                    <th className="px-3 py-2.5 text-left">Assigned Faculty</th>
                    <th className="px-3 py-2.5 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200">
                  {allocations.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="px-4 py-6 text-center text-slate-500">
                        No teams match the current filters.
                      </td>
                    </tr>
                  ) : (
                    allocations.map((t) => (
                      <tr key={t.team_id}>
                        <td className="px-3 py-2.5 font-mono font-extrabold text-[#010D47]">
                          <Link to={`/admin/teams/${t.team_id}`} className="hover:underline">
                            {t.team_number}
                          </Link>
                        </td>
                        <td className="px-3 py-2.5 font-bold">{t.team_size}P</td>
                        <td className="px-3 py-2.5 text-xs">
                          <div className="font-bold text-slate-900">
                            {t.leader_name} ({t.leader_registration_number})
                          </div>
                          <div className="text-slate-500">
                            {t.members.map((m) => `${m.student_name} [${m.section}]`).join(', ')}
                          </div>
                        </td>
                        <td className="px-3 py-2.5">
                          {t.is_allocated ? (
                            <span className="inline-flex rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-bold text-emerald-800">
                              {t.faculty_name}
                            </span>
                          ) : (
                            <span className="inline-flex rounded-full bg-[#FF6600]/15 px-2.5 py-0.5 text-xs font-bold text-[#FF6600]">
                              Unallocated
                            </span>
                          )}
                        </td>
                        <td className="px-3 py-2.5 text-right whitespace-nowrap">
                          <div className="inline-flex items-center gap-1.5">
                            <button
                              type="button"
                              onClick={() => openAssignModal(t)}
                              className="btn-primary py-1.5 px-3 text-xs"
                            >
                              {t.is_allocated ? 'Change Faculty' : 'Assign Faculty'}
                            </button>
                            {t.is_allocated && (
                              <button
                                type="button"
                                onClick={() => setUnallocateTarget(t)}
                                className="inline-flex items-center gap-1 rounded-xl border border-red-200 bg-red-50 px-2.5 py-1.5 text-xs font-bold text-red-700 hover:bg-red-100 transition cursor-pointer"
                              >
                                <Trash2 className="h-3.5 w-3.5" />
                                Remove Allocation
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>

            {allocTotalPages > 1 && (
              <div className="flex items-center justify-end gap-2">
                <button
                  type="button"
                  disabled={allocPage <= 1}
                  onClick={() => setAllocPage((p) => Math.max(1, p - 1))}
                  className="btn-outline py-1 px-3 text-xs"
                >
                  Previous
                </button>
                <span className="text-xs font-semibold text-slate-600">
                  Page {allocPage} / {allocTotalPages}
                </span>
                <button
                  type="button"
                  disabled={allocPage >= allocTotalPages}
                  onClick={() => setAllocPage((p) => Math.min(allocTotalPages, p + 1))}
                  className="btn-secondary py-1 px-3 text-xs"
                >
                  Next
                </button>
              </div>
            )}
          </div>

          {/* Recent Allocation History */}
          <div className="portal-card p-5 space-y-3">
            <h2 className="text-base font-bold text-[#010D47] flex items-center gap-2">
              <History className="h-4 w-4 text-[#FF6600]" />
              Recent Allocation &amp; Reassignment History
            </h2>
            {history.length === 0 ? (
              <p className="text-xs text-slate-500">No allocation history logged yet.</p>
            ) : (
              <div className="overflow-x-auto rounded-xl border border-slate-200">
                <table className="min-w-full divide-y divide-slate-200 text-xs">
                  <thead className="bg-slate-50 text-slate-600 font-bold uppercase">
                    <tr>
                      <th className="px-3 py-2 text-left">When</th>
                      <th className="px-3 py-2 text-left">Team</th>
                      <th className="px-3 py-2 text-left">Action</th>
                      <th className="px-3 py-2 text-left">Previous Faculty</th>
                      <th className="px-3 py-2 text-left">New Faculty</th>
                      <th className="px-3 py-2 text-left">Changed By</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200">
                    {history.map((h) => (
                      <tr key={h.id}>
                        <td className="px-3 py-2 text-slate-500">
                          {new Date(h.changed_at).toLocaleString()}
                        </td>
                        <td className="px-3 py-2 font-mono font-bold text-[#010D47]">
                          {h.team_number}
                        </td>
                        <td className="px-3 py-2 font-bold">{h.action}</td>
                        <td className="px-3 py-2 text-slate-600">{h.previous_faculty_name || '—'}</td>
                        <td className="px-3 py-2 font-semibold text-emerald-700">
                          {h.new_faculty_name || '—'}
                        </td>
                        <td className="px-3 py-2 text-slate-600">{h.changed_by}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {/* SECTION 5: UNALLOCATED TEAMS */}
      {activeTab === 'unallocated' && (
        <div className="portal-card p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-bold text-[#010D47]">
                Unallocated Student Teams
              </h2>
              <p className="text-xs text-slate-500">
                Assign registered teams directly to an active CSE faculty member.
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <input
                type="text"
                value={teamSearch}
                onChange={(e) => setTeamSearch(e.target.value)}
                placeholder="Search Team ID / Reg.No..."
                className="rounded-xl border border-slate-300 px-3 py-1.5 text-xs sm:text-sm"
              />
              <select
                value={teamSizeFilter}
                onChange={(e) => {
                  setTeamSizeFilter(e.target.value)
                  setAllocPage(1)
                }}
                className="rounded-xl border border-slate-300 px-3 py-1.5 text-xs sm:text-sm"
              >
                <option value="">All Sizes</option>
                <option value="2">2P Teams</option>
                <option value="3">3P Teams</option>
                <option value="4">4P Teams</option>
              </select>
            </div>
          </div>

          <div className="space-y-3">
            {allocations.length === 0 ? (
              <p className="py-8 text-center text-sm text-slate-500">
                All matching registered teams have been allocated to faculty!
              </p>
            ) : (
              allocations.map((t) => (
                <div
                  key={t.team_id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-[#F5F7FC] p-4"
                >
                  <div className="space-y-1 min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-sm font-extrabold text-[#010D47]">
                        {t.team_number}
                      </span>
                      <span className="rounded-full bg-[#010D47] px-2 py-0.5 text-[11px] font-bold text-[#00FFFF]">
                        {t.team_size}P
                      </span>
                    </div>
                    <p className="text-xs font-semibold text-slate-700">
                      Leader: {t.leader_name} ({t.leader_registration_number})
                    </p>
                    <p className="text-xs text-slate-500">
                      Members: {t.members.map((m) => `${m.student_name} (${m.registration_number}, ${m.section})`).join(' • ')}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => openAssignModal(t)}
                    className="btn-primary py-2 px-4 text-xs"
                  >
                    Assign to Faculty
                  </button>
                </div>
              ))
            )}
          </div>
        </div>
      )}

      {/* SECTION 6: FACULTY-WISE REPORTS (EXCEL & PDF) */}
      {activeTab === 'reports' && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {REPORT_CARDS.map((card) => (
            <div key={card.key} className="portal-card p-5 flex flex-col justify-between gap-4">
              <div>
                <h3 className="text-base font-bold text-[#010D47]">{card.title}</h3>
                <p className="mt-1 text-xs text-slate-500 leading-relaxed">{card.desc}</p>
              </div>
              <div className="flex flex-wrap gap-2.5">
                <button
                  type="button"
                  disabled={downloadingKey === `${card.key}:xlsx`}
                  onClick={() => handleDownloadReport(card.key, 'xlsx')}
                  className="btn-secondary flex-1 py-2 px-3 text-xs"
                >
                  <Download className="h-3.5 w-3.5 text-[#00FFFF]" />
                  {downloadingKey === `${card.key}:xlsx` ? 'Exporting...' : 'Export Excel (.xlsx)'}
                </button>
                <button
                  type="button"
                  disabled={downloadingKey === `${card.key}:pdf`}
                  onClick={() => handleDownloadReport(card.key, 'pdf')}
                  className="btn-primary flex-1 py-2 px-3 text-xs"
                >
                  <FileText className="h-3.5 w-3.5" />
                  {downloadingKey === `${card.key}:pdf` ? 'Exporting...' : 'Export PDF (.pdf)'}
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Pagination Footer for Master / Subjects / Allocation summary */}
      {(activeTab === 'master' || activeTab === 'subjects' || activeTab === 'allocations') &&
        totalCount > 0 && (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm">
            <span className="text-slate-600">
              Showing page <strong className="text-[#010D47]">{page}</strong> of{' '}
              <strong className="text-[#010D47]">{totalPages}</strong> ({totalCount} faculty records)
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

      {/* Add / Edit Faculty Modal */}
      {showFacultyModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#010D47]/60 p-3 sm:p-4">
          <div className="w-full max-w-2xl max-h-[90vh] overflow-y-auto rounded-2xl bg-white p-5 sm:p-6 shadow-2xl space-y-4">
            <h2 className="text-lg font-bold text-[#010D47]">
              {editingFacultyId ? 'Edit Faculty Details' : 'Add Faculty Member'}
            </h2>
            {facultyModalError && <AlertBanner type="error">{facultyModalError}</AlertBanner>}
            <form onSubmit={handleSaveFaculty} noValidate className="space-y-4">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div className="sm:col-span-2">
                  <label className="block text-xs font-bold uppercase text-slate-600 mb-1">
                    Faculty Name *
                  </label>
                  <input
                    type="text"
                    required
                    value={facultyForm.name}
                    onChange={(e) => {
                      setFacultyModalError('')
                      setFacultyForm({ ...facultyForm, name: e.target.value })
                    }}
                    placeholder="e.g., Dr. K. Rajasekhar"
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold uppercase text-slate-600 mb-1">
                    Faculty ID (Optional)
                  </label>
                  <input
                    type="text"
                    maxLength={20}
                    disabled={Boolean(editingFacultyId)}
                    value={facultyForm.faculty_code}
                    onChange={(e) => {
                      setFacultyModalError('')
                      setFacultyForm({
                        ...facultyForm,
                        faculty_code: e.target.value.toUpperCase().replace(/[^A-Z0-9_-]/g, ''),
                      })
                    }}
                    placeholder="Auto-generated if blank (e.g. FAC046)"
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm font-mono disabled:bg-slate-100"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold uppercase text-slate-600 mb-1">
                    Email Address (Optional)
                  </label>
                  <input
                    type="email"
                    value={facultyForm.email}
                    onChange={(e) => {
                      setFacultyModalError('')
                      setFacultyForm({ ...facultyForm, email: e.target.value })
                    }}
                    placeholder="faculty@college.edu"
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                {!editingFacultyId && (
                  <div>
                    <label className="block text-xs font-bold uppercase text-slate-600 mb-1">
                      Original S.No (Optional)
                    </label>
                    <input
                      type="number"
                      min="1"
                      value={facultyForm.original_serial_number}
                      onChange={(e) =>
                        setFacultyForm({ ...facultyForm, original_serial_number: e.target.value })
                      }
                      placeholder="Auto-assign next if blank"
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                    />
                  </div>
                )}
                <div>
                  <label className="block text-xs font-bold uppercase text-slate-600 mb-1">
                    Department *
                  </label>
                  <input
                    type="text"
                    required
                    value={facultyForm.department}
                    onChange={(e) => setFacultyForm({ ...facultyForm, department: e.target.value })}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold uppercase text-slate-600 mb-1">
                    Designation
                  </label>
                  <input
                    type="text"
                    value={facultyForm.designation}
                    onChange={(e) => setFacultyForm({ ...facultyForm, designation: e.target.value })}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold uppercase text-slate-600 mb-1">
                    Mobile
                  </label>
                  <input
                    type="tel"
                    value={facultyForm.mobile}
                    onChange={(e) => {
                      setFacultyModalError('')
                      setFacultyForm({ ...facultyForm, mobile: e.target.value })
                    }}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold uppercase text-slate-600 mb-1">
                    Year / Semester
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <input
                      type="text"
                      placeholder="Year"
                      value={facultyForm.year}
                      onChange={(e) => setFacultyForm({ ...facultyForm, year: e.target.value })}
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                    />
                    <input
                      type="text"
                      placeholder="Semester"
                      value={facultyForm.semester}
                      onChange={(e) => setFacultyForm({ ...facultyForm, semester: e.target.value })}
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                    />
                  </div>
                </div>
                <div>
                  <label className="block text-xs font-bold uppercase text-slate-600 mb-1">
                    Section &amp; Status
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <input
                      type="text"
                      placeholder="Section"
                      value={facultyForm.section}
                      onChange={(e) => setFacultyForm({ ...facultyForm, section: e.target.value })}
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                    />
                    <select
                      value={facultyForm.status}
                      onChange={(e) => setFacultyForm({ ...facultyForm, status: e.target.value })}
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                    >
                      <option value="Active">Active</option>
                      <option value="Inactive">Inactive</option>
                    </select>
                  </div>
                </div>
                <div className="sm:col-span-2">
                  <label className="block text-xs font-bold uppercase text-slate-600 mb-1">
                    Subjects Assigned
                  </label>
                  <input
                    type="text"
                    value={facultyForm.subjects_assigned}
                    onChange={(e) =>
                      setFacultyForm({ ...facultyForm, subjects_assigned: e.target.value })
                    }
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
                <div className="sm:col-span-2">
                  <label className="block text-xs font-bold uppercase text-slate-600 mb-1">
                    Additional Administrative Responsibilities
                  </label>
                  <input
                    type="text"
                    value={facultyForm.admin_responsibilities}
                    onChange={(e) =>
                      setFacultyForm({ ...facultyForm, admin_responsibilities: e.target.value })
                    }
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                  />
                </div>
              </div>
              <div className="flex flex-col-reverse sm:flex-row justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowFacultyModal(false)}
                  className="btn-outline"
                >
                  Cancel
                </button>
                <button type="submit" disabled={savingFaculty} className="btn-primary">
                  {savingFaculty ? 'Saving...' : 'Save Faculty'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Assign / Reassign Team Modal */}
      {assignModalTeam && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#010D47]/60 p-3 sm:p-4">
          <div className="w-full max-w-md rounded-2xl bg-white p-5 sm:p-6 shadow-2xl space-y-4">
            <h2 className="text-lg font-bold text-[#010D47]">
              {assignModalTeam.is_allocated ? 'Reassign' : 'Assign'} Team {assignModalTeam.team_number}
            </h2>
            <p className="text-xs text-slate-500">
              {assignModalTeam.team_size}P Team • Leader: {assignModalTeam.leader_name} ({assignModalTeam.leader_registration_number})
            </p>
            <form onSubmit={handleSaveTeamAllocation} className="space-y-4">
              <div>
                <label className="block text-xs font-bold uppercase text-slate-600 mb-1">
                  Select Active Faculty *
                </label>
                <select
                  required
                  value={assignFacultyId}
                  onChange={(e) => setAssignFacultyId(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                >
                  <option value="">Choose faculty supervisor...</option>
                  {allFacultiesForSelect.map((f) => (
                    <option key={f.id} value={f.id}>
                      #{f.original_serial_number} {f.name} ({f.total_teams} teams)
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-bold uppercase text-slate-600 mb-1">
                  Reason / Remarks (Optional)
                </label>
                <input
                  type="text"
                  value={assignReason}
                  onChange={(e) => setAssignReason(e.target.value)}
                  placeholder="Optional workload or domain balance note"
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div className="flex flex-col-reverse sm:flex-row justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setAssignModalTeam(null)}
                  className="btn-outline"
                >
                  Cancel
                </button>
                <button type="submit" disabled={assigning} className="btn-primary">
                  {assigning ? 'Saving...' : 'Confirm Allocation'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Remove Faculty Confirmation Dialog */}
      <ConfirmDialog
        open={Boolean(removeTarget)}
        title={removeTarget ? `Remove ${removeTarget.name}` : 'Remove Faculty Member'}
        message="Are you sure you want to remove this faculty member?"
        confirmLabel="Remove Faculty"
        cancelLabel="Cancel"
        loading={removingFaculty}
        loadingLabel="Removing..."
        onCancel={() => setRemoveTarget(null)}
        onConfirm={handleConfirmRemoveFaculty}
      />

      {/* Remove Team Allocation Confirmation Dialog */}
      <ConfirmDialog
        open={Boolean(unallocateTarget)}
        title={
          unallocateTarget
            ? `Remove Allocation — ${unallocateTarget.team_number}`
            : 'Remove Team Allocation'
        }
        message={
          unallocateTarget
            ? `Are you sure you want to remove ${unallocateTarget.faculty_name} from Team ${unallocateTarget.team_number}? The registered student team and its history will remain intact.`
            : ''
        }
        confirmLabel="Remove Allocation"
        cancelLabel="Cancel"
        loading={unallocating}
        loadingLabel="Removing..."
        onCancel={() => setUnallocateTarget(null)}
        onConfirm={handleConfirmUnallocate}
      />

      {/* Stop Faculty Selection Server Confirmation Dialog */}
      <ConfirmDialog
        open={confirmStopServerOpen}
        title="Stop Faculty Selection Server"
        message="Are you sure you want to stop the Faculty Selection Server? Faculty selection and team allocation operations will be disabled until restarted."
        confirmLabel="Stop Server"
        cancelLabel="Cancel"
        loading={serverActionLoading}
        loadingLabel="Stopping..."
        onCancel={() => setConfirmStopServerOpen(false)}
        onConfirm={handleConfirmStopServer}
      />
    </div>
  )
}
