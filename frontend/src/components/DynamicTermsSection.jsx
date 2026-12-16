import { BookOpen, CheckCircle2, FileCheck2, Layers, Sparkles } from 'lucide-react'
import { Link } from 'react-router-dom'
import {
  TERMS_ACCEPTANCE_DECLARATION,
  TERMS_VERSION,
  getTermsForTeamSize,
} from '../services/validation'

export default function DynamicTermsSection({
  teamSize,
  accepted = false,
  onAcceptChange = null,
  showCheckbox = true,
  error = '',
}) {
  const terms = getTermsForTeamSize(teamSize)

  if (!terms) {
    return (
      <section className="rounded-2xl border border-amber-300 bg-amber-50 p-5 sm:p-6 shadow-xs space-y-3">
        <div className="flex items-center gap-2 text-[#010D47] font-bold text-base">
          <FileCheck2 className="h-5 w-5 text-[#FF6600] shrink-0" />
          Terms &amp; Conditions
        </div>
        <p className="text-sm text-amber-900">
          Your selected team size is currently unavailable. Please select a team size (2, 3, or 4 members) to view the applicable terms and conditions.
        </p>
        <Link
          to="/register/team-size"
          className="inline-flex items-center gap-1 text-xs font-bold text-[#010D47] hover:text-[#FF6600] underline"
        >
          Select Team Size →
        </Link>
      </section>
    )
  }

  return (
    <section
      aria-label="Terms and Conditions"
      data-team-size={teamSize}
      data-terms-version={TERMS_VERSION}
      className="rounded-2xl border border-slate-200 bg-white p-5 sm:p-6 shadow-xs space-y-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#010D47] text-[#00FFFF]">
            <FileCheck2 className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-base sm:text-lg font-bold text-[#010D47]">
              Terms &amp; Conditions
            </h2>
            <p className="text-xs text-slate-500">
              Applicable for your selected team size ({teamSize} Members)
            </p>
          </div>
        </div>
        <span className="rounded-full bg-[#010D47] px-3 py-1 text-xs font-bold text-[#00FFFF]">
          Team of {teamSize} Members
        </span>
      </div>

      {/* 1. Team Development Requirements */}
      <div className="rounded-xl border border-[#010D47]/15 bg-[#F5F7FC] p-4 space-y-3">
        <div className="flex items-start gap-3">
          <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-white text-[#010D47] border border-slate-200">
            <Layers className="h-4 w-4 text-[#FF6600]" />
          </div>
          <div className="space-y-1.5 flex-1">
            <h3 className="text-xs font-bold uppercase tracking-wide text-[#010D47]">
              1. Team Development Requirements
            </h3>
            <p className="text-sm font-medium text-slate-800 leading-relaxed">
              {terms.team_development}
            </p>
          </div>
        </div>

        {terms.product_development && (
          <div className="border-t border-slate-200 pt-3 flex items-start gap-3">
            <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-white text-[#010D47] border border-slate-200">
              <Sparkles className="h-4 w-4 text-[#010D47]" />
            </div>
            <div className="space-y-1 flex-1">
              <h4 className="text-xs font-bold uppercase tracking-wide text-[#FF6600]">
                Additional Product Development Requirement
              </h4>
              <p className="text-sm font-medium text-slate-800 leading-relaxed">
                {terms.product_development}
              </p>
            </div>
          </div>
        )}
      </div>

      {/* 2. Additional Opportunity */}
      <div className="rounded-xl border border-slate-200 bg-white p-4">
        <div className="flex items-start gap-3">
          <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-[#010D47]/5 text-[#010D47]">
            <BookOpen className="h-4 w-4 text-[#010D47]" />
          </div>
          <div className="space-y-1 flex-1">
            <h3 className="text-xs font-bold uppercase tracking-wide text-[#010D47]">
              2. Additional Opportunity
            </h3>
            <p className="text-sm text-slate-700 leading-relaxed">
              {terms.additional_opportunity}
            </p>
          </div>
        </div>
      </div>

      {/* 3. Mandatory Acceptance Checkbox */}
      {showCheckbox ? (
        <div className="space-y-2 border-t border-slate-200 pt-4">
          <label
            htmlFor="terms-accept-checkbox"
            className={`flex items-start gap-3 rounded-xl border p-4 cursor-pointer select-none transition ${
              accepted
                ? 'border-emerald-300 bg-emerald-50/60'
                : 'border-slate-300 bg-[#F5F7FC] hover:border-[#010D47]'
            }`}
          >
            <input
              id="terms-accept-checkbox"
              type="checkbox"
              checked={Boolean(accepted)}
              onChange={(e) => onAcceptChange?.(e.target.checked)}
              className="mt-1 h-4 w-4 rounded border-slate-300 text-[#FF6600] focus:ring-[#FF6600] shrink-0 cursor-pointer"
            />
            <span className="text-sm font-medium text-[#010D47] leading-relaxed">
              {TERMS_ACCEPTANCE_DECLARATION}
            </span>
          </label>
          {error && <p className="text-xs font-medium text-red-600">{error}</p>}
        </div>
      ) : (
        <div className="flex items-start gap-2.5 rounded-xl border border-emerald-200 bg-emerald-50/70 p-4 text-xs sm:text-sm font-medium text-emerald-900">
          <CheckCircle2 className="h-4 w-4 text-emerald-700 shrink-0 mt-0.5" />
          <span>{TERMS_ACCEPTANCE_DECLARATION}</span>
        </div>
      )}
    </section>
  )
}
