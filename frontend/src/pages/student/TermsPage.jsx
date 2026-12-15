import { useNavigate } from 'react-router-dom'
import { ArrowLeft, FileCheck2 } from 'lucide-react'
import { CONFIRMATION_STATEMENT } from '../../services/validation'

const TERMS = [
  'The team leader certifies that all registration numbers, names, CGPA, sections, email addresses, mobile numbers, GitHub links, and LinkedIn links belong accurately to the respective students.',
  'All members in a team must belong exclusively to Group A (A1, A2, A3) or exclusively to Group B (A4, A5, A6). Cross-group teams are strictly prohibited.',
  'Each team must consist of 2 to 4 students and include at least one Male student and one Female student.',
  'Each student may appear in only one submitted team across the entire college registration portal.',
  'Upon clicking Final Submit, an atomic sequential Team Number (GA-XXX or GB-XXX) is generated and stored permanently in PostgreSQL along with this terms acceptance timestamp.',
  'Submitted registrations are immutable. Students cannot edit, swap, or delete team members after submission.',
]

export default function TermsPage() {
  const navigate = useNavigate()

  return (
    <div className="mx-auto max-w-3xl px-4 py-8 sm:px-6">
      <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8 space-y-6">
        <div className="flex items-center gap-3 border-b border-slate-200 pb-4">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#010D47] text-[#00FFFF]">
            <FileCheck2 className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-2xl font-bold text-[#010D47]">
              Terms and Conditions
            </h1>
            <p className="text-xs text-slate-500">
              College Team Registration Declaration &amp; Policy
            </p>
          </div>
        </div>

        <ol className="space-y-3 list-decimal pl-5 text-sm text-slate-700 leading-relaxed">
          {TERMS.map((term) => (
            <li key={term} className="pl-1">
              {term}
            </li>
          ))}
        </ol>

        <div className="rounded-2xl border border-[#010D47]/20 bg-[#F5F7FC] p-4 text-sm font-medium text-[#010D47]">
          <p className="text-xs font-bold uppercase tracking-wide text-[#FF6600] mb-1">
            Official Confirmation Statement
          </p>
          “{CONFIRMATION_STATEMENT}”
        </div>

        <div className="flex justify-start">
          <button
            type="button"
            onClick={() => navigate(-1)}
            className="btn-secondary"
          >
            <ArrowLeft className="h-4 w-4 text-[#00FFFF]" />
            Go Back
          </button>
        </div>
      </div>
    </div>
  )
}
