import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowRight, BookOpen, BookOpenCheck } from 'lucide-react'
import { useTeamDraft } from '../../context/TeamDraftContext'
import StepProgress from '../../components/StepProgress'

const COLUMN_ONE_RULES = [
  {
    num: 1,
    title: 'Team Size',
    text: 'Each team must have 2, 3, or 4 members.',
  },
  {
    num: 2,
    title: 'Gender Composition',
    text: 'Every team must include at least one Male and one Female student.',
  },
  {
    num: 3,
    title: 'Team Leader',
    text: 'Only one student per team can submit the registration and will be considered the Team Leader.',
  },
]

const COLUMN_TWO_RULES = [
  {
    num: 4,
    title: 'Group Flexibility',
    text: 'Students can form teams with any III CSE students across sections A1 to A6.',
  },
  {
    num: 5,
    title: 'No Duplicate Registrations',
    text: 'Each student can register in only one team.',
  },
  {
    num: 6,
    title: 'No Changes After Registration',
    text: 'Team members and team composition cannot be changed after registration.',
  },
]

const EXPECTED_OUTCOMES = [
  {
    title: 'Team of 2 Members',
    text: 'Design, develop, and successfully deploy an application.',
  },
  {
    title: 'Team of 3 Members',
    text: 'Design, develop, deploy an application, and work towards obtaining a patent.',
  },
  {
    title: 'Team of 4 Members',
    text: 'Design, develop, deploy an application, and prepare a research publication paper.',
  },
]

function RuleCard({ num, title, text }) {
  return (
    <div className="flex items-start gap-3 rounded-xl border border-slate-200 bg-[#F5F7FC] p-3.5">
      <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[#010D47] text-xs font-bold text-[#00FFFF]">
        {num}
      </span>
      <div className="min-w-0">
        <p className="text-sm font-bold text-[#010D47] leading-snug">{title}</p>
        <p className="mt-0.5 text-xs sm:text-sm text-slate-700 leading-relaxed">
          {text}
        </p>
      </div>
    </div>
  )
}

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
    <div className="mx-auto max-w-5xl px-4 py-6 sm:px-6">
      <StepProgress current="rules" />

      <div className="rounded-3xl border border-slate-200 bg-white shadow-sm overflow-hidden">
        <div className="bg-[#010D47] px-6 py-4 text-white sm:px-7 border-b border-[#00FFFF]/25">
          <div className="flex items-center gap-3">
            <BookOpenCheck className="h-6 w-6 text-[#00FFFF] shrink-0" />
            <div>
              <h1 className="text-lg sm:text-xl font-bold text-white">
                Rules &amp; Regulations
              </h1>
              <p className="text-xs sm:text-sm text-slate-200">
                III CSE Assignment Team Formation Guidelines
              </p>
            </div>
          </div>
        </div>

        <div className="p-5 sm:p-6 space-y-5">
          {/* Two-Column Rules Grid: Col 1 (1-3), Col 2 (4-6) */}
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            <div className="space-y-3">
              {COLUMN_ONE_RULES.map((rule) => (
                <RuleCard key={rule.num} {...rule} />
              ))}
            </div>
            <div className="space-y-3">
              {COLUMN_TWO_RULES.map((rule) => (
                <RuleCard key={rule.num} {...rule} />
              ))}
            </div>
          </div>

          {/* Expected Outcomes: Three Equal-Width Cards */}
          <div>
            <p className="text-xs font-bold uppercase tracking-wide text-[#010D47] mb-2.5">
              Expected Outcomes
            </p>
            <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
              {EXPECTED_OUTCOMES.map((item) => (
                <div
                  key={item.title}
                  className="rounded-xl border border-slate-200 bg-[#F5F7FC] p-3.5"
                >
                  <p className="text-xs font-bold text-[#010D47] mb-1">
                    {item.title}
                  </p>
                  <p className="text-xs sm:text-sm text-slate-700 leading-relaxed">
                    {item.text}
                  </p>
                </div>
              ))}
            </div>
          </div>

          {/* Additional Opportunity */}
          <div className="flex items-start gap-3 rounded-xl border border-cyan-300/70 bg-cyan-50/70 px-4 py-3 text-xs sm:text-sm text-[#010D47]">
            <BookOpen className="h-4 w-4 text-[#010D47] shrink-0 mt-0.5" />
            <div>
              <span className="font-bold">Additional Opportunity: </span>
              <span className="text-slate-700">
                All teams may also publish a <strong className="text-[#010D47]">Book Chapter</strong>, depending on their mentor&apos;s guidance and approval.
              </span>
            </div>
          </div>

          {/* Final Advisory Footer Note */}
          <p className="rounded-xl border border-[#FF6600]/30 bg-[#FF6600]/8 px-4 py-2.5 text-xs sm:text-sm font-medium text-[#010D47]">
            Form your teams carefully, consult your members and mentors, and register only after finalizing your team.
          </p>

          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between border-t border-slate-200 pt-4">
            <label className="flex items-center gap-2.5 cursor-pointer select-none">
              <input
                id="rules-accept-checkbox"
                type="checkbox"
                checked={accepted}
                onChange={(e) => handleToggle(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-[#FF6600] focus:ring-[#FF6600] cursor-pointer shrink-0"
              />
              <span className="text-xs sm:text-sm font-medium text-[#010D47]">
                I have carefully read and understood all the rules and regulations. I agree to follow them.
              </span>
            </label>

            <button
              type="button"
              disabled={!accepted}
              onClick={handleContinue}
              className="btn-primary py-2.5 px-6 shrink-0 disabled:opacity-50 disabled:cursor-not-allowed"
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
