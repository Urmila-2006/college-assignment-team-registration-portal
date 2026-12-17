import { Check } from 'lucide-react'
import { Link } from 'react-router-dom'

const STEPS = [
  { key: 'rules', label: 'Rules', to: '/rules' },
  { key: 'size', label: 'Team Size', to: '/register/team-size' },
  { key: 'members', label: 'Member Details', to: '/register/members' },
  { key: 'review', label: 'Review & Submit', to: null },
  { key: 'success', label: 'Registered', to: null },
]

export default function StepProgress({ current }) {
  const currentIdx = STEPS.findIndex((s) => s.key === current)

  return (
    <div className="mb-6 rounded-2xl border border-slate-200 bg-white p-3 sm:p-4 shadow-xs overflow-x-auto">
      <ol className="flex min-w-max sm:min-w-0 flex-nowrap sm:flex-wrap items-center justify-between gap-3 sm:gap-2">
        {STEPS.map((step, idx) => {
          const isDone = idx < currentIdx
          const isCurrent = idx === currentIdx
          const content = (
            <>
              <span
                className={`flex h-7 w-7 items-center justify-center rounded-full text-xs font-bold transition ${
                  isDone
                    ? 'bg-[#010D47] text-[#00FFFF]'
                    : isCurrent
                    ? 'bg-[#FF6600] text-white ring-4 ring-[#FF6600]/20'
                    : 'bg-[#F5F7FC] text-slate-400 border border-slate-200'
                }`}
              >
                {isDone ? <Check className="h-4 w-4" /> : idx + 1}
              </span>
              <span
                className={`text-xs sm:text-sm font-semibold ${
                  isCurrent
                    ? 'text-[#FF6600]'
                    : isDone
                    ? 'text-[#010D47]'
                    : 'text-slate-400'
                }`}
              >
                {step.label}
              </span>
            </>
          )

          return (
            <li key={step.key} className="flex items-center gap-2">
              {step.to && current !== 'success' ? (
                <Link
                  to={step.to}
                  className="inline-flex items-center gap-2 hover:opacity-85 transition"
                >
                  {content}
                </Link>
              ) : (
                <span className="inline-flex items-center gap-2">{content}</span>
              )}
              {idx < STEPS.length - 1 && (
                <span
                  className={`hidden sm:inline-block mx-2 h-0.5 w-8 ${
                    isDone ? 'bg-[#010D47]' : 'bg-slate-200'
                  }`}
                />
              )}
            </li>
          )
        })}
      </ol>
    </div>
  )
}
