import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowRight, BookOpenCheck, ShieldAlert } from 'lucide-react'
import { useTeamDraft } from '../../context/TeamDraftContext'
import StepProgress from '../../components/StepProgress'

const RULES = [
  'Each team must contain a minimum of 2 members.',
  'Each team can contain a maximum of 4 members.',
  'Every team must contain at least one boy and one girl.',
  'The logged-in student will automatically become the team leader.',
  'The team leader is responsible for entering the details of all team members.',
  'All members must belong to the same group.',
  'Each student can participate in only one team.',
  'Once the team is submitted, no changes are allowed.',
  'The team leader must verify all information before submission.',
]

export default function RulesPage() {
  const { rulesAccepted, setRulesAccepted } = useTeamDraft()
  const [accepted, setAccepted] = useState(Boolean(rulesAccepted))
  const navigate = useNavigate()

  const handleToggle = (checked) => {
    setAccepted(checked)
    setRulesAccepted(checked)
  }

  const handleContinue = () => {
    if (!accepted) return
    setRulesAccepted(true)
    navigate('/register/team-size')
  }

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
      <StepProgress current="rules" />

      <div className="rounded-3xl border border-slate-200 bg-white shadow-sm overflow-hidden">
        <div className="bg-[#010D47] px-6 py-6 text-white sm:px-8 border-b border-[#00FFFF]/25">
          <div className="flex items-center gap-3">
            <BookOpenCheck className="h-7 w-7 text-[#00FFFF]" />
            <div>
              <h1 className="text-2xl font-bold text-white">Rules and Regulations</h1>
              <p className="text-sm text-slate-200 mt-0.5">
                Read every team formation rule carefully before proceeding.
              </p>
            </div>
          </div>
        </div>

        <div className="p-6 sm:p-8 space-y-6">
          <ol className="space-y-3">
            {RULES.map((rule, index) => (
              <li
                key={rule}
                className="flex items-start gap-3.5 rounded-xl border border-slate-200 bg-[#F5F7FC] p-4"
              >
                <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-[#010D47] text-xs font-bold text-[#00FFFF]">
                  {index + 1}
                </span>
                <p className="text-sm sm:text-base font-medium text-[#010D47] leading-relaxed">
                  {rule}
                </p>
              </li>
            ))}
          </ol>

          <div className="flex items-start gap-3 rounded-xl border border-[#FF6600]/30 bg-[#FF6600]/8 p-4 text-sm text-[#010D47]">
            <ShieldAlert className="h-5 w-5 text-[#FF6600] shrink-0 mt-0.5" />
            <p>
              <strong>Important:</strong> Group A includes sections{' '}
              <strong>A1, A2, A3</strong> and Group B includes sections{' '}
              <strong>A4, A5, A6</strong>. Submissions are permanently locked
              and verified against college PostgreSQL records.
            </p>
          </div>

          <label className="flex items-start gap-3 rounded-xl border border-[#010D47]/20 bg-[#F5F7FC] p-4 cursor-pointer select-none">
            <input
              id="rules-accept-checkbox"
              type="checkbox"
              checked={accepted}
              onChange={(e) => handleToggle(e.target.checked)}
              className="mt-0.5 h-5 w-5 rounded border-slate-300 text-[#FF6600] focus:ring-[#FF6600] cursor-pointer shrink-0"
            />
            <span className="text-sm font-medium text-[#010D47] leading-relaxed">
              I have carefully read and understood all the rules and regulations. I agree to follow them.
            </span>
          </label>

          <div className="flex justify-end pt-2">
            <button
              type="button"
              disabled={!accepted}
              onClick={handleContinue}
              className="btn-primary py-3 px-6 disabled:opacity-50 disabled:cursor-not-allowed"
            >
              Next
              <ArrowRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
