import { useNavigate } from 'react-router-dom'
import { ArrowLeft, FileCheck2 } from 'lucide-react'
import { useTeamDraft } from '../../context/TeamDraftContext'
import DynamicTermsSection from '../../components/DynamicTermsSection'

export default function TermsPage() {
  const navigate = useNavigate()
  const { teamSize } = useTeamDraft()

  return (
    <div className="mx-auto max-w-3xl px-4 py-8 sm:px-6 space-y-6">
      <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8 space-y-6">
        <div className="flex items-center gap-3 border-b border-slate-200 pb-4">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#010D47] text-[#00FFFF]">
            <FileCheck2 className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-2xl font-bold text-[#010D47]">
              Terms &amp; Conditions
            </h1>
            <p className="text-xs text-slate-500">
              Team Development Requirements &amp; Additional Opportunity for your selected team size
            </p>
          </div>
        </div>

        <DynamicTermsSection teamSize={teamSize} showCheckbox={false} />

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
