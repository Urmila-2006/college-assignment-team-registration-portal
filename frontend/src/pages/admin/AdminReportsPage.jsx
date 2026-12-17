import { useEffect, useState } from 'react'
import {
  Database,
  Download,
  FileArchive,
  FileSpreadsheet,
  ShieldCheck,
  UserCheck,
  UserMinus,
  Users,
} from 'lucide-react'
import { api } from '../../services/api'
import { ReportsGridSkeleton } from '../../components/Skeletons'
import AlertBanner from '../../components/AlertBanner'

const REPORT_CARDS = [
  {
    filename: 'Registered_Students.xlsx',
    title: '1. Registered Students',
    description:
      'All registered teams grouped with merged Team Number, (Leader) label, HTNO, Mobile, Email, Gender, CGPA, Section & links.',
    icon: UserCheck,
    statKey: 'registered_students',
    statLabel: 'Students',
  },
  {
    filename: 'Not_Registered_Students.xlsx',
    title: '2. Not Registered Students',
    description:
      'All students who have not yet registered in any team (HTNO, Name, Gender, Section).',
    icon: UserMinus,
    statKey: 'not_registered_students',
    statLabel: 'Students',
  },
  {
    filename: 'Two_Member_Teams.xlsx',
    title: '3. Two-Member Teams',
    description:
      'All registered 2-member teams formatted with merged Team Number, (Leader) label, Contact, CGPA, Section & profile links.',
    icon: Users,
    statKey: 'two_member_teams',
    statLabel: 'Teams',
  },
  {
    filename: 'Three_Member_Teams.xlsx',
    title: '4. Three-Member Teams',
    description:
      'All registered 3-member teams formatted with merged Team Number, (Leader) label, Contact, CGPA, Section & profile links.',
    icon: Users,
    statKey: 'three_member_teams',
    statLabel: 'Teams',
  },
  {
    filename: 'Four_Member_Teams.xlsx',
    title: '5. Four-Member Teams',
    description:
      'All registered 4-member teams formatted with merged Team Number, (Leader) label, Contact, CGPA, Section & profile links.',
    icon: Users,
    statKey: 'four_member_teams',
    statLabel: 'Teams',
  },
  {
    filename: 'Complete_Student_Database.xlsx',
    title: '6. Complete Student Database',
    description:
      'Entire master student database (Registration Number, Name, Gender, Section, DOB, Status).',
    icon: Database,
    statKey: 'total_students',
    statLabel: 'Students',
  },
  {
    filename: 'Complete_Team_Details.xlsx',
    title: '7. Complete Team Details',
    description:
      'All registered teams with merged Team Number, (Leader) marker, HTNO, Contact, CGPA, Section, GitHub & LinkedIn links.',
    icon: ShieldCheck,
    statKey: 'total_teams',
    statLabel: 'Teams',
  },
]

export default function AdminReportsPage() {
  const [downloading, setDownloading] = useState('')
  const [error, setError] = useState('')
  const [stats, setStats] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api
      .getAdminStats()
      .then((data) => setStats(data))
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [])

  const handleDownloadSingle = async (filename) => {
    setError('')
    setDownloading(filename)
    try {
      await api.downloadExcelReport(filename)
    } catch (err) {
      setError(err.message || `Failed to download ${filename}`)
    } finally {
      setDownloading('')
    }
  }

  const handleDownloadZip = async () => {
    setError('')
    setDownloading('ZIP')
    try {
      await api.downloadAllReportsZip()
    } catch (err) {
      setError(err.message || 'Failed to download ZIP archive.')
    } finally {
      setDownloading('')
    }
  }

  const getCountForCard = (key) => {
    if (!stats) return null
    if (key === 'registered_students') return stats.total_registered_students
    if (key === 'not_registered_students') return stats.students_not_registered
    if (key === 'two_member_teams') return stats.two_member_teams
    if (key === 'three_member_teams') return stats.three_member_teams
    if (key === 'four_member_teams') return stats.four_member_teams
    if (key === 'total_students') return stats.total_students
    if (key === 'total_teams') return stats.total_teams
    return null
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-[#010D47]">
            Excel Reports Center
          </h1>
          <p className="text-sm text-slate-500">
            Seven separate live PostgreSQL Excel exports formatted with Registration Numbers and Sections (A1–A6).
          </p>
        </div>

        <button
          type="button"
          disabled={downloading === 'ZIP'}
          onClick={handleDownloadZip}
          className="btn-primary py-2.5 px-5 text-sm"
        >
          <FileArchive className="h-4 w-4" />
          {downloading === 'ZIP'
            ? 'Generating ZIP...'
            : 'Download All 7 Reports (ZIP)'}
        </button>
      </div>

      {error && <AlertBanner type="error">{error}</AlertBanner>}

      {loading ? (
        <ReportsGridSkeleton />
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {REPORT_CARDS.map((r) => {
            const Icon = r.icon || FileSpreadsheet
            const countVal = getCountForCard(r.statKey)
            return (
              <div
                key={r.filename}
                className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-xs hover:border-[#010D47]/35 transition"
              >
                <div>
                  <div className="flex items-center justify-between mb-3">
                    <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#010D47] text-[#00FFFF]">
                      <Icon className="h-5 w-5" />
                    </div>
                    {countVal !== null && (
                      <span className="rounded-full bg-[#F5F7FC] border border-slate-200 px-2.5 py-0.5 text-xs font-bold text-[#010D47]">
                        {countVal} {r.statLabel}
                      </span>
                    )}
                  </div>
                  <h2 className="text-base font-bold text-[#010D47]">
                    {r.title}
                  </h2>
                  <p className="mt-1 text-xs text-slate-600 leading-relaxed">
                    {r.description}
                  </p>
                  <p className="mt-2 font-mono text-[11px] text-slate-400">
                    {r.filename}
                  </p>
                </div>

                <button
                  type="button"
                  disabled={downloading === r.filename}
                  onClick={() => handleDownloadSingle(r.filename)}
                  className="mt-5 w-full btn-secondary py-2 px-4 text-xs"
                >
                  <Download className="h-4 w-4 text-[#00FFFF]" />
                  {downloading === r.filename ? 'Generating...' : `Download ${r.filename}`}
                </button>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
