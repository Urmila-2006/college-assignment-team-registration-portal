import { useState } from 'react'
import {
  Download,
  FileSpreadsheet,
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
  const [file, setFile] = useState(null)
  const [uploading, setUploading] = useState(false)
  const [uploadError, setUploadError] = useState('')
  const [result, setResult] = useState(null)

  const handleUpload = async (e) => {
    e.preventDefault()
    setUploadError('')
    setResult(null)
    if (!file) {
      setUploadError('Please select a .csv or .xlsx file to upload.')
      return
    }
    setUploading(true)
    try {
      const res = await api.uploadStudentsFile(file)
      setResult(res)
      setFile(null)
    } catch (err) {
      setUploadError(err.message || 'Upload failed.')
    } finally {
      setUploading(false)
    }
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-[#010D47]">
            Student Data Management
          </h1>
          <p className="text-sm text-slate-500">
            Upload a student roster Excel (.xlsx) or CSV (.csv) file to add or update student master records.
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
    </div>
  )
}
