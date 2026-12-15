import { useState } from 'react'
import { Download, FileSpreadsheet, Upload } from 'lucide-react'
import { api } from '../../services/api'
import AlertBanner from '../../components/AlertBanner'

export default function AdminUploadPage() {
  const [file, setFile] = useState(null)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState(null)

  const handleUpload = async (e) => {
    e.preventDefault()
    setError('')
    setResult(null)
    if (!file) {
      setError('Please select a .csv or .xlsx file to upload.')
      return
    }
    setUploading(true)
    try {
      const res = await api.uploadStudentsFile(file)
      setResult(res)
      setFile(null)
    } catch (err) {
      setError(err.message || 'Upload failed.')
    } finally {
      setUploading(false)
    }
  }

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-[#010D47]">
            Student Data Upload
          </h1>
          <p className="text-sm text-slate-500">
            Bulk preload student registration numbers, names, and dates of birth
            from CSV or Excel (.xlsx).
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

      <div className="portal-card p-6 space-y-5">
        {error && <AlertBanner type="error">{error}</AlertBanner>}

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

      {result && (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs space-y-4">
          <h2 className="text-lg font-bold text-slate-900">Import Summary</h2>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
            <div className="rounded-xl bg-slate-50 p-3 border border-slate-200">
              <p className="text-xs text-slate-500">Total Rows</p>
              <p className="text-xl font-extrabold text-slate-900">
                {result.total_rows}
              </p>
            </div>
            <div className="rounded-xl bg-emerald-50 p-3 border border-emerald-200">
              <p className="text-xs text-emerald-700">Imported</p>
              <p className="text-xl font-extrabold text-emerald-900">
                {result.imported_count}
              </p>
            </div>
            <div className="rounded-xl bg-blue-50 p-3 border border-blue-200">
              <p className="text-xs text-blue-700">Updated</p>
              <p className="text-xl font-extrabold text-blue-900">
                {result.updated_count}
              </p>
            </div>
            <div className="rounded-xl bg-amber-50 p-3 border border-amber-200">
              <p className="text-xs text-amber-700">Skipped</p>
              <p className="text-xl font-extrabold text-amber-900">
                {result.skipped_count}
              </p>
            </div>
            <div className="rounded-xl bg-red-50 p-3 border border-red-200">
              <p className="text-xs text-red-700">Failed</p>
              <p className="text-xl font-extrabold text-red-900">
                {result.failed_count}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap gap-3 text-xs font-semibold">
            <span className="rounded-full bg-emerald-100 px-3 py-1 text-emerald-800">
              Group A (Green): {result.group_a_count}
            </span>
            <span className="rounded-full bg-amber-100 px-3 py-1 text-amber-800">
              Group B (Orange): {result.group_b_count}
            </span>
          </div>

          {result.errors.length > 0 && (
            <div className="overflow-x-auto rounded-xl border border-red-200">
              <table className="min-w-full divide-y divide-red-200 text-xs">
                <thead className="bg-red-50 text-red-800">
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
                      <td className="px-3 py-2 font-mono">
                        {err.registration_number || '—'}
                      </td>
                      <td className="px-3 py-2 text-red-700">{err.error}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
