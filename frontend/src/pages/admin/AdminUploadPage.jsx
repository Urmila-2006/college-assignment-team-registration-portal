import { useCallback, useEffect, useState } from 'react'
import {
  AlertTriangle,
  CheckCircle2,
  Database,
  Download,
  FileSpreadsheet,
  History,
  RefreshCw,
  Upload,
} from 'lucide-react'
import { api } from '../../services/api'
import AlertBanner from '../../components/AlertBanner'

function SummaryStatCard({ label, value, tone = 'slate' }) {
  const styles = {
    slate: 'bg-slate-50 border-slate-200 text-slate-900',
    emerald: 'bg-emerald-50 border-emerald-200 text-emerald-900',
    blue: 'bg-blue-50 border-blue-200 text-blue-900',
    amber: 'bg-amber-50 border-amber-200 text-amber-900',
    purple: 'bg-violet-50 border-violet-200 text-violet-900',
    red: 'bg-red-50 border-red-200 text-red-900',
  }
  const labelStyles = {
    slate: 'text-slate-500',
    emerald: 'text-emerald-700',
    blue: 'text-blue-700',
    amber: 'text-amber-700',
    purple: 'text-violet-700',
    red: 'text-red-700',
  }
  return (
    <div className={`rounded-xl border p-3 ${styles[tone] || styles.slate}`}>
      <p className={`text-xs font-semibold ${labelStyles[tone] || labelStyles.slate}`}>
        {label}
      </p>
      <p className="mt-0.5 text-xl font-extrabold">{value}</p>
    </div>
  )
}

function ImportSummaryBlock({ title, result }) {
  if (!result) return null
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-lg font-bold text-[#010D47]">{title}</h2>
          {result.filename && (
            <p className="text-xs text-slate-500 mt-0.5">
              Source file: <span className="font-mono font-semibold">{result.filename}</span>
            </p>
          )}
        </div>
        {result.dry_run && (
          <span className="rounded-full bg-amber-100 px-3 py-1 text-xs font-bold text-amber-900">
            Preview Only — Not Yet Applied
          </span>
        )}
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
        <SummaryStatCard label="Total Excel Rows" value={result.total_rows} tone="slate" />
        <SummaryStatCard label="Newly Added" value={result.imported_count} tone="emerald" />
        <SummaryStatCard label="Updated" value={result.updated_count} tone="blue" />
        <SummaryStatCard
          label="Unchanged"
          value={result.unchanged_count ?? result.skipped_count}
          tone="amber"
        />
        <SummaryStatCard
          label="Duplicates"
          value={result.duplicate_count ?? 0}
          tone="slate"
        />
        <SummaryStatCard
          label="Invalid"
          value={result.invalid_count ?? result.failed_count}
          tone="red"
        />
        <SummaryStatCard
          label="Manual Verify"
          value={result.manual_verification_count ?? 0}
          tone="purple"
        />
      </div>

      {result.preview_changes && result.preview_changes.length > 0 && (
        <div className="space-y-2">
          <h3 className="text-sm font-bold text-[#010D47]">
            Records to Add / Update ({result.preview_changes.length})
          </h3>
          <div className="max-h-72 overflow-auto rounded-xl border border-slate-200">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-[#010D47] text-white sticky top-0">
                <tr>
                  <th className="px-3 py-2 text-left">Action</th>
                  <th className="px-3 py-2 text-left">Reg. No</th>
                  <th className="px-3 py-2 text-left">Student Name</th>
                  <th className="px-3 py-2 text-left">Section</th>
                  <th className="px-3 py-2 text-left">CGPA Change</th>
                  <th className="px-3 py-2 text-left">Changed Fields</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {result.preview_changes.slice(0, 150).map((item, idx) => (
                  <tr key={`${item.registration_number}-${idx}`}>
                    <td className="px-3 py-2">
                      <span
                        className={`inline-flex rounded-full px-2 py-0.5 text-[10px] font-bold ${
                          item.action === 'INSERT'
                            ? 'bg-emerald-100 text-emerald-800'
                            : item.action === 'DELETE'
                            ? 'bg-red-100 text-red-800'
                            : 'bg-blue-100 text-blue-800'
                        }`}
                      >
                        {item.action}
                      </span>
                    </td>
                    <td className="px-3 py-2 font-mono font-bold text-[#010D47]">
                      {item.registration_number}
                    </td>
                    <td className="px-3 py-2 font-semibold text-slate-800">{item.name}</td>
                    <td className="px-3 py-2">{item.section || '—'}</td>
                    <td className="px-3 py-2 font-semibold">
                      {item.action === 'INSERT'
                        ? item.new_cgpa_display || 'Not Available'
                        : `${item.previous_cgpa_display || 'Not Available'} → ${item.new_cgpa_display || 'Not Available'}`}
                    </td>
                    <td className="px-3 py-2 text-slate-600">
                      {(item.changed_fields || []).join(', ')}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {result.preview_changes.length > 150 && (
            <p className="text-xs text-slate-500">
              Showing first 150 of {result.preview_changes.length} changed records.
            </p>
          )}
        </div>
      )}

      {result.manual_verification_rows && result.manual_verification_rows.length > 0 && (
        <div className="space-y-2">
          <h3 className="text-sm font-bold text-violet-900">
            Records Requiring Manual Verification ({result.manual_verification_rows.length})
          </h3>
          <div className="max-h-56 overflow-auto rounded-xl border border-violet-200">
            <table className="min-w-full divide-y divide-violet-200 text-xs">
              <thead className="bg-violet-50 text-violet-900 sticky top-0">
                <tr>
                  <th className="px-3 py-2 text-left">Row</th>
                  <th className="px-3 py-2 text-left">Registration No</th>
                  <th className="px-3 py-2 text-left">Notice</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-violet-100 bg-white">
                {result.manual_verification_rows.map((mv, i) => (
                  <tr key={i}>
                    <td className="px-3 py-2 font-bold">{mv.row_number || '—'}</td>
                    <td className="px-3 py-2 font-mono font-semibold">
                      {mv.registration_number || '—'}
                    </td>
                    <td className="px-3 py-2 text-violet-900">{mv.error}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {result.errors && result.errors.length > 0 && (
        <div className="space-y-2">
          <h3 className="text-sm font-bold text-red-800">
            Invalid Records ({result.errors.length})
          </h3>
          <div className="max-h-56 overflow-auto rounded-xl border border-red-200">
            <table className="min-w-full divide-y divide-red-200 text-xs">
              <thead className="bg-red-50 text-red-800 sticky top-0">
                <tr>
                  <th className="px-3 py-2 text-left">Row</th>
                  <th className="px-3 py-2 text-left">Registration No</th>
                  <th className="px-3 py-2 text-left">Error</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-red-100 bg-white">
                {result.errors.map((err, i) => (
                  <tr key={i}>
                    <td className="px-3 py-2 font-bold">{err.row_number}</td>
                    <td className="px-3 py-2 font-mono">{err.registration_number || '—'}</td>
                    <td className="px-3 py-2 text-red-700">{err.error}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}

export default function AdminUploadPage() {
  const [overview, setOverview] = useState(null)
  const [loadingOverview, setLoadingOverview] = useState(true)
  const [overviewError, setOverviewError] = useState('')

  const [replaceMissing, setReplaceMissing] = useState(false)
  const [previewLoading, setPreviewLoading] = useState(false)
  const [previewResult, setPreviewResult] = useState(null)
  const [importingLatest, setImportingLatest] = useState(false)
  const [latestActionError, setLatestActionError] = useState('')
  const [latestSuccessMsg, setLatestSuccessMsg] = useState('')

  const [file, setFile] = useState(null)
  const [uploading, setUploading] = useState(false)
  const [uploadError, setUploadError] = useState('')
  const [result, setResult] = useState(null)

  const loadOverview = useCallback(async () => {
    setLoadingOverview(true)
    setOverviewError('')
    try {
      const data = await api.getStudentDataManagement()
      setOverview(data)
    } catch (err) {
      setOverviewError(err.message || 'Failed to load student data overview.')
    } finally {
      setLoadingOverview(false)
    }
  }, [])

  useEffect(() => {
    loadOverview()
  }, [loadOverview])

  const handlePreviewLatestExcel = async () => {
    setLatestActionError('')
    setLatestSuccessMsg('')
    setPreviewLoading(true)
    try {
      const preview = await api.previewLatestStudentExcel({
        replace_missing: replaceMissing,
      })
      setPreviewResult(preview)
    } catch (err) {
      setPreviewResult(null)
      setLatestActionError(
        err.message || 'Unable to inspect the Excel file in backend/data/.'
      )
    } finally {
      setPreviewLoading(false)
    }
  }

  const handleConfirmLatestImport = async () => {
    setLatestActionError('')
    setLatestSuccessMsg('')
    setImportingLatest(true)
    try {
      const res = await api.importLatestStudentExcel({
        replace_missing: replaceMissing,
      })
      setResult(res)
      setPreviewResult(null)
      setLatestSuccessMsg(
        `Imported ${res.filename || 'latest Excel'} successfully: ${res.imported_count} added, ${res.updated_count} updated, ${res.unchanged_count ?? res.skipped_count} unchanged.`
      )
      await loadOverview()
    } catch (err) {
      setLatestActionError(err.message || 'Failed to import latest student Excel.')
    } finally {
      setImportingLatest(false)
    }
  }

  const handleUpload = async (e) => {
    e.preventDefault()
    setUploadError('')
    setResult(null)
    setLatestSuccessMsg('')
    if (!file) {
      setUploadError('Please select a .csv or .xlsx file to upload.')
      return
    }
    setUploading(true)
    try {
      const res = await api.uploadStudentsFile(file, {
        replace_missing: replaceMissing,
      })
      setResult(res)
      setFile(null)
      await loadOverview()
    } catch (err) {
      setUploadError(err.message || 'Upload failed.')
    } finally {
      setUploading(false)
    }
  }

  const latestFile = overview?.latest_data_file
  const lastImport = overview?.last_import

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-[#010D47]">
            Student Data Management
          </h1>
          <p className="text-sm text-slate-500">
            Refresh student master records and CGPA directly from{' '}
            <code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs font-semibold text-[#010D47]">
              backend/data/
            </code>{' '}
            or upload a roster file manually.
          </p>
        </div>

        <button
          type="button"
          onClick={() => api.downloadStudentsTemplate()}
          className="btn-secondary py-2 px-4 text-xs sm:text-sm"
        >
          <Download className="h-4 w-4 text-[#00FFFF]" />
          Download Sample Excel Template
        </button>
      </div>

      {overviewError && <AlertBanner type="error">{overviewError}</AlertBanner>}

      {/* Overview Cards */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <div className="portal-card p-5 space-y-2">
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-500">
              <FileSpreadsheet className="h-4 w-4 text-[#010D47]" />
              Current Data File
            </span>
            {latestFile?.found && (
              <span
                className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase ${
                  latestFile.is_new_or_modified
                    ? 'bg-amber-100 text-amber-800'
                    : 'bg-emerald-100 text-emerald-800'
                }`}
              >
                {latestFile.is_new_or_modified ? 'Ready to Import' : 'Up to Date'}
              </span>
            )}
          </div>
          {loadingOverview ? (
            <p className="text-xs text-slate-400">Checking backend/data/...</p>
          ) : latestFile?.found ? (
            <>
              <p className="text-sm font-bold text-[#010D47] break-all">
                {latestFile.filename}
              </p>
              <p className="text-xs text-slate-500">
                Modified:{' '}
                {latestFile.modified_at
                  ? new Date(latestFile.modified_at).toLocaleString()
                  : '—'}
              </p>
            </>
          ) : (
            <p className="text-xs font-semibold text-amber-700">
              No Excel/CSV file detected in backend/data/.
            </p>
          )}
        </div>

        <div className="portal-card p-5 space-y-2">
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-500">
              <History className="h-4 w-4 text-[#010D47]" />
              Last Import Status
            </span>
            <span
              className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase ${
                !lastImport
                  ? 'bg-slate-100 text-slate-600'
                  : lastImport.status === 'SUCCESS'
                  ? 'bg-emerald-100 text-emerald-800'
                  : lastImport.status === 'PARTIAL'
                  ? 'bg-amber-100 text-amber-800'
                  : 'bg-red-100 text-red-800'
              }`}
            >
              {lastImport ? lastImport.status : 'NEVER IMPORTED'}
            </span>
          </div>
          {lastImport ? (
            <>
              <p className="text-sm font-bold text-[#010D47] truncate">
                {lastImport.filename}
              </p>
              <p className="text-xs text-slate-500">
                {new Date(lastImport.created_at).toLocaleString()} • by{' '}
                {lastImport.admin_username}
              </p>
              <p className="text-xs text-slate-600">
                Added {lastImport.inserted_count} • Updated {lastImport.updated_count} •
                Unchanged {lastImport.unchanged_count}
              </p>
            </>
          ) : (
            <p className="text-xs text-slate-500">
              No logged imports recorded yet. Click Import Latest Student Excel below.
            </p>
          )}
        </div>

        <div className="portal-card p-5 space-y-2">
          <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-500">
            <Database className="h-4 w-4 text-[#010D47]" />
            Database Records
          </span>
          <p className="text-2xl font-extrabold text-[#010D47]">
            {overview?.total_students_in_db ?? '—'}{' '}
            <span className="text-xs font-semibold text-slate-500">students</span>
          </p>
          <p className="text-xs text-slate-600">
            With CGPA:{' '}
            <strong className="text-emerald-700">
              {overview?.students_with_cgpa ?? 0}
            </strong>{' '}
            • Not Available:{' '}
            <strong className="text-amber-700">
              {overview?.students_without_cgpa ?? 0}
            </strong>
          </p>
        </div>
      </div>

      {/* Automatic backend/data Refresh Card */}
      <div className="portal-card p-6 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h2 className="text-base font-bold text-[#010D47]">
              Refresh From backend/data/ Excel File
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Reads the latest Excel file inside <code className="font-mono">backend/data/</code>, validates records, previews additions &amp; CGPA changes, and updates PostgreSQL safely without disturbing registered teams.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={loadOverview}
              disabled={loadingOverview}
              className="btn-outline py-2 px-3 text-xs"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loadingOverview ? 'animate-spin' : ''}`} />
              Rescan Folder
            </button>
            <button
              type="button"
              onClick={handlePreviewLatestExcel}
              disabled={previewLoading || importingLatest || !latestFile?.found}
              className="btn-primary py-2.5 px-5 text-xs sm:text-sm disabled:opacity-50"
            >
              <FileSpreadsheet className="h-4 w-4" />
              {previewLoading ? 'Validating Excel...' : 'Import Latest Student Excel'}
            </button>
          </div>
        </div>

        <label className="inline-flex items-center gap-2 text-xs text-slate-600 cursor-pointer select-none">
          <input
            type="checkbox"
            checked={replaceMissing}
            onChange={(e) => {
              setReplaceMissing(e.target.checked)
              setPreviewResult(null)
            }}
            className="h-4 w-4 rounded border-slate-300 text-[#010D47]"
          />
          <span>
            Full replacement mode: remove <strong>unregistered</strong> students absent from Excel (registered team members are always preserved).
          </span>
        </label>

        {latestActionError && <AlertBanner type="error">{latestActionError}</AlertBanner>}
        {latestSuccessMsg && (
          <AlertBanner type="success" title="Import Complete">
            {latestSuccessMsg}
          </AlertBanner>
        )}

        {previewResult && (
          <div className="space-y-4 pt-2 border-t border-slate-200">
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4">
              <div className="flex items-start gap-2.5 text-xs text-amber-900">
                <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5 text-amber-700" />
                <div>
                  <p className="font-bold">
                    Review &amp; Confirm Import ({previewResult.filename})
                  </p>
                  <p>
                    {previewResult.imported_count} new student(s) will be inserted and{' '}
                    {previewResult.updated_count} existing student(s) will be updated.
                    Existing teams and team allocations will remain intact.
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setPreviewResult(null)}
                  disabled={importingLatest}
                  className="btn-outline py-2 px-4 text-xs"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  onClick={handleConfirmLatestImport}
                  disabled={importingLatest}
                  className="btn-primary py-2 px-5 text-xs"
                >
                  <CheckCircle2 className="h-4 w-4" />
                  {importingLatest ? 'Applying Changes...' : 'Confirm & Import'}
                </button>
              </div>
            </div>

            <ImportSummaryBlock
              title="Validation & Diff Preview"
              result={previewResult}
            />
          </div>
        )}
      </div>

      {result && <ImportSummaryBlock title="Latest Import Summary" result={result} />}

      {/* Manual Upload Card */}
      <div className="portal-card p-6 space-y-5">
        <div>
          <h2 className="text-base font-bold text-[#010D47]">
            Manual Roster Upload (.xlsx / .csv)
          </h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Alternatively, upload an Excel or CSV file directly from your computer.
          </p>
        </div>

        {uploadError && <AlertBanner type="error">{uploadError}</AlertBanner>}

        <form onSubmit={handleUpload} className="space-y-4">
          <label className="flex flex-col items-center justify-center rounded-2xl border-2 border-dashed border-slate-300 bg-[#F5F7FC] p-8 cursor-pointer hover:border-[#010D47] hover:bg-white transition">
            <FileSpreadsheet className="h-10 w-10 text-[#010D47] mb-2" />
            <span className="text-sm font-bold text-[#010D47]">
              {file ? file.name : 'Choose a .csv or .xlsx student roster file'}
            </span>
            <span className="text-xs text-slate-500 mt-1">
              Initial login credentials are verified from each student’s DOB
            </span>
            <input
              type="file"
              accept=".csv,.xlsx,.xlsm"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              className="hidden"
            />
          </label>

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={uploading || !file}
              className="btn-primary py-2.5 px-6"
            >
              <Upload className="h-4 w-4" />
              {uploading ? 'Uploading & Importing...' : 'Upload Student Roster'}
            </button>
          </div>
        </form>
      </div>

      {/* Import History */}
      {overview?.recent_logs && overview.recent_logs.length > 0 && (
        <div className="portal-card p-6 space-y-4">
          <h2 className="text-base font-bold text-[#010D47]">
            Recent Import History
          </h2>
          <div className="overflow-x-auto rounded-xl border border-slate-200">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-[#010D47] text-white">
                <tr>
                  <th className="px-3 py-2.5 text-left">Date &amp; Time</th>
                  <th className="px-3 py-2.5 text-left">Source</th>
                  <th className="px-3 py-2.5 text-left">Filename</th>
                  <th className="px-3 py-2.5 text-left">Admin</th>
                  <th className="px-3 py-2.5 text-left">Status</th>
                  <th className="px-3 py-2.5 text-right">Total</th>
                  <th className="px-3 py-2.5 text-right">Added</th>
                  <th className="px-3 py-2.5 text-right">Updated</th>
                  <th className="px-3 py-2.5 text-right">Unchanged</th>
                  <th className="px-3 py-2.5 text-right">Invalid</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {overview.recent_logs.map((log) => (
                  <tr key={log.id}>
                    <td className="px-3 py-2 whitespace-nowrap text-slate-600">
                      {new Date(log.created_at).toLocaleString()}
                    </td>
                    <td className="px-3 py-2 font-mono font-semibold text-slate-700">
                      {log.source_type}
                    </td>
                    <td className="px-3 py-2 font-semibold text-[#010D47]">
                      {log.filename}
                    </td>
                    <td className="px-3 py-2">{log.admin_username}</td>
                    <td className="px-3 py-2">
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                          log.status === 'SUCCESS'
                            ? 'bg-emerald-100 text-emerald-800'
                            : log.status === 'PARTIAL'
                            ? 'bg-amber-100 text-amber-800'
                            : 'bg-red-100 text-red-800'
                        }`}
                      >
                        {log.status}
                      </span>
                    </td>
                    <td className="px-3 py-2 text-right font-semibold">{log.total_rows}</td>
                    <td className="px-3 py-2 text-right font-semibold text-emerald-700">
                      {log.inserted_count}
                    </td>
                    <td className="px-3 py-2 text-right font-semibold text-blue-700">
                      {log.updated_count}
                    </td>
                    <td className="px-3 py-2 text-right text-amber-700">
                      {log.unchanged_count}
                    </td>
                    <td className="px-3 py-2 text-right text-red-700">
                      {log.invalid_count}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}
