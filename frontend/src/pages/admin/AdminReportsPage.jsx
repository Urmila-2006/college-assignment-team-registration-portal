import { useEffect, useState } from 'react'
import { Download, FileArchive, FileSpreadsheet } from 'lucide-react'
import { api } from '../../services/api'
import { ReportsGridSkeleton } from '../../components/Skeletons'
import AlertBanner from '../../components/AlertBanner'

const REPORTS = [
  {
    filename: 'Group_A_2_Members.xlsx',
    title: 'Group A — 2 Members',
    group: 'Group A',
    size: 2,
  },
  {
    filename: 'Group_A_3_Members.xlsx',
    title: 'Group A — 3 Members',
    group: 'Group A',
    size: 3,
  },
  {
    filename: 'Group_A_4_Members.xlsx',
    title: 'Group A — 4 Members',
    group: 'Group A',
    size: 4,
  },
  {
    filename: 'Group_B_2_Members.xlsx',
    title: 'Group B — 2 Members',
    group: 'Group B',
    size: 2,
  },
  {
    filename: 'Group_B_3_Members.xlsx',
    title: 'Group B — 3 Members',
    group: 'Group B',
    size: 3,
  },
  {
    filename: 'Group_B_4_Members.xlsx',
    title: 'Group B — 4 Members',
    group: 'Group B',
    size: 4,
  },
]

const STATUS_REPORTS = [
  {
    filename: 'Group_A_Registered_Students.xlsx',
    title: 'Group A – Registered Students',
    group: 'Group A',
    registered: true,
  },
  {
    filename: 'Group_A_Not_Registered_Students.xlsx',
    title: 'Group A – Not Registered Students',
    group: 'Group A',
    registered: false,
  },
  {
    filename: 'Group_B_Registered_Students.xlsx',
    title: 'Group B – Registered Students',
    group: 'Group B',
    registered: true,
  },
  {
    filename: 'Group_B_Not_Registered_Students.xlsx',
    title: 'Group B – Not Registered Students',
    group: 'Group B',
    registered: false,
  },
]

export default function AdminReportsPage() {
  const [downloading, setDownloading] = useState('')
  const [error, setError] = useState('')
  const [counts, setCounts] = useState({})
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api
      .getAdminTeams()
      .then((teams) => {
        const list = Array.isArray(teams) ? teams : teams?.items || []
        const nextCounts = {}
        list.forEach((t) => {
          const key = `${t.group_name}|${t.team_size}`
          nextCounts[key] = (nextCounts[key] || 0) + 1
        })
        setCounts(nextCounts)
      })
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

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-[#010D47]">
            Excel Reports Center
          </h1>
          <p className="text-sm text-slate-500">
            Generated dynamically from live PostgreSQL records using openpyxl.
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
            : 'Download All 6 Reports (ZIP)'}
        </button>
      </div>

      {error && <AlertBanner type="error">{error}</AlertBanner>}

      {loading ? (
        <ReportsGridSkeleton />
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {REPORTS.map((r) => {
              const teamCount = counts[`${r.group}|${r.size}`] ?? 0
              const isGroupA = r.group === 'Group A'
              return (
                <div
                  key={r.filename}
                  className="flex flex-col justify-between rounded-2xl border border-slate-200 bg-white p-5 shadow-xs"
                >
                  <div>
                    <div className="flex items-center justify-between mb-3">
                      <div
                        className={`flex h-10 w-10 items-center justify-center rounded-xl border ${
                          isGroupA
                            ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                            : 'bg-amber-50 text-amber-700 border-amber-200'
                        }`}
                      >
                        <FileSpreadsheet className="h-5 w-5" />
                      </div>
                      <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-bold text-slate-700">
                        {teamCount} {teamCount === 1 ? 'Team' : 'Teams'}
                      </span>
                    </div>
                    <h2 className="text-base font-bold text-slate-900">{r.title}</h2>
                    <p className="mt-1 font-mono text-xs text-slate-500">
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
                    {downloading === r.filename ? 'Generating...' : 'Download .xlsx'}
                  </button>
                </div>
              )
            })}
          </div>

          {/* Separate Registered & Not Registered Reports by Group */}
          <div className="space-y-3">
            <div>
              <h2 className="text-lg font-extrabold text-[#010D47]">
                Registered &amp; Not Registered Student Reports (By Group)
              </h2>
              <p className="text-xs text-slate-500">
                Separate Group A and Group B Excel workbooks reflecting live PostgreSQL team membership.
              </p>
            </div>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              {STATUS_REPORTS.map((r) => {
                const isGroupA = r.group === 'Group A'
                return (
                  <div
                    key={r.filename}
                    className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs"
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-2 mb-1.5">
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                            isGroupA
                              ? 'bg-emerald-100 text-emerald-800'
                              : 'bg-amber-100 text-amber-800'
                          }`}
                        >
                          {r.group}
                        </span>
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                            r.registered
                              ? 'bg-[#010D47] text-[#00FFFF]'
                              : 'bg-[#FF6600]/12 text-[#FF6600]'
                          }`}
                        >
                          {r.registered ? 'Registered' : 'Not Registered'}
                        </span>
                      </div>
                      <h3 className="text-sm font-bold text-[#010D47]">
                        {r.title}
                      </h3>
                      <p className="mt-0.5 font-mono text-[11px] text-slate-500 truncate">
                        {r.filename}
                      </p>
                    </div>
                    <button
                      type="button"
                      disabled={downloading === r.filename}
                      onClick={() => handleDownloadSingle(r.filename)}
                      className="btn-secondary py-2 px-4 text-xs shrink-0"
                    >
                      <Download className="h-4 w-4 text-[#00FFFF]" />
                      {downloading === r.filename ? 'Generating...' : 'Download .xlsx'}
                    </button>
                  </div>
                )
              })}
            </div>
          </div>
        </>
      )}
    </div>
  )
}
