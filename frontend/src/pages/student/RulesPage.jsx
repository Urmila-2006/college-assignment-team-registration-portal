import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  AlertTriangle,
  ArrowRight,
  Award,
  BookOpen,
  BookOpenCheck,
  Target,
} from 'lucide-react'
import { useTeamDraft } from '../../context/TeamDraftContext'
import StepProgress from '../../components/StepProgress'

const TEAM_FORMATION_RULES = [
  {
    title: 'Team Size:',
    text: 'Each team must consist of 2, 3, or 4 members.',
  },
  {
    title: 'Gender Composition:',
    text: 'Every team must include at least one boy and one girl. Teams consisting entirely of boys or entirely of girls are strictly not allowed.',
  },
  {
    title: 'Team Leader:',
    text: 'Only one student from each team is permitted to enter the team details. That student will be considered the Team Leader.',
  },
  {
    title: 'Group Flexibility:',
    text: 'Students can form teams with any III CSE students, irrespective of their sections/groups.',
  },
  {
    title: 'No Duplicate Registrations:',
    text: 'A student can register in only one team. Registering in multiple teams is strictly prohibited.',
  },
  {
    title: 'No Changes After Registration:',
    text: 'Once a team is registered, no changes in team members or team composition will be permitted.',
  },
]

const EXPECTED_OUTCOMES = [
  {
    sizeLabel: 'Team of 2 Members',
    outcome: 'Design and develop an application and deploy it successfully.',
  },
  {
    sizeLabel: 'Team of 3 Members',
    outcome:
      'Design, develop, and deploy an application, and also work towards obtaining a patent, and Must Transform to Industry Ready product.',
  },
  {
    sizeLabel: 'Team of 4 Members',
    outcome:
      'Design, develop, and deploy an application, and prepare a research publication paper.',
  },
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
            <BookOpenCheck className="h-7 w-7 text-[#00FFFF] shrink-0" />
            <div>
              <h1 className="text-xl sm:text-2xl font-bold text-white">
                Important Instructions for Assignment Team Formation
              </h1>
              <p className="text-sm text-slate-200 mt-1">
                All III CSE students are instructed to follow the below guidelines while forming their assignment teams.
              </p>
            </div>
          </div>
        </div>

        <div className="p-6 sm:p-8 space-y-6">
          {/* 1. Rules & Guidelines */}
          <ol className="space-y-3">
            {TEAM_FORMATION_RULES.map((rule, index) => (
              <li
                key={rule.title}
                className="flex items-start gap-3.5 rounded-xl border border-slate-200 bg-[#F5F7FC] p-4"
              >
                <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-[#010D47] text-xs font-bold text-[#00FFFF]">
                  {index + 1}
                </span>
                <p className="text-sm sm:text-base text-[#010D47] leading-relaxed">
                  <strong className="font-bold">{rule.title}</strong>{' '}
                  <span className="font-medium text-slate-700">{rule.text}</span>
                </p>
              </li>
            ))}
          </ol>

          {/* 2. Important Note - Expected Outcomes Based on Team Size */}
          <section className="rounded-2xl border-2 border-[#010D47]/20 bg-[#F5F7FC] p-5 sm:p-6 space-y-4">
            <div className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#010D47] text-[#00FFFF]">
                <Target className="h-5 w-5" />
              </div>
              <h2 className="text-base sm:text-lg font-bold text-[#010D47]">
                Important Note – Expected Outcomes Based on Team Size
              </h2>
            </div>

            <ul className="space-y-3">
              {EXPECTED_OUTCOMES.map((item) => (
                <li
                  key={item.sizeLabel}
                  className="rounded-xl border border-slate-200 bg-white p-4 text-sm text-[#010D47] leading-relaxed shadow-2xs"
                >
                  <span className="inline-block rounded-md bg-[#010D47] px-2.5 py-0.5 text-xs font-bold text-[#00FFFF] mr-2">
                    {item.sizeLabel}
                  </span>
                  <span className="font-medium text-slate-700">
                    {item.outcome}
                  </span>
                </li>
              ))}
            </ul>
          </section>

          {/* 3. Additional Opportunity */}
          <section className="flex items-start gap-3.5 rounded-2xl border border-cyan-300/70 bg-cyan-50/70 p-5 text-[#010D47]">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#010D47] text-[#00FFFF]">
              <BookOpen className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-sm sm:text-base font-bold text-[#010D47]">
                Additional Opportunity
              </h2>
              <p className="mt-1 text-sm text-slate-700 leading-relaxed">
                All teams may also publish a <strong className="text-[#010D47]">Book Chapter</strong>, depending entirely on their mentor&apos;s guidance and approval.
              </p>
            </div>
          </section>

          {/* 4. Final Advisory */}
          <section className="flex items-start gap-3 rounded-2xl border border-[#FF6600]/35 bg-[#FF6600]/8 p-5 text-sm text-[#010D47]">
            <AlertTriangle className="h-5 w-5 text-[#FF6600] shrink-0 mt-0.5" />
            <div>
              <p className="font-bold text-[#010D47] flex items-center gap-1.5">
                <Award className="h-4 w-4 text-[#FF6600]" />
                Final Advisory
              </p>
              <p className="mt-1 text-slate-800 leading-relaxed">
                &ldquo;All students are advised to form their teams carefully, discuss with their respective members and mentors, and register only after finalizing their team. Strictly adhere to the above guidelines.&rdquo;
              </p>
            </div>
          </section>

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
