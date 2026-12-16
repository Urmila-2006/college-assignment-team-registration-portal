import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { AlertCircle, ArrowLeft, ArrowRight, FileCheck2, Users } from 'lucide-react'
import { api } from '../../services/api'
import { useTeamDraft } from '../../context/TeamDraftContext'
import { CONFIRMATION_STATEMENT, validateTeamDraft } from '../../services/validation'
import StepProgress from '../../components/StepProgress'
import StudentDetailFormCard from '../../components/StudentDetailFormCard'
import AlertBanner from '../../components/AlertBanner'
import { TeamMembersSkeleton } from '../../components/Skeletons'

const TERMS_REQUIRED_MESSAGE =
  'Please accept the Terms & Conditions before proceeding to review your team details.'

export default function TeamMembersPage() {
  const {
    rulesAccepted,
    termsAccepted,
    setTermsAccepted,
    teamSize,
    setTeamSize,
    members,
    updateMember,
    applyLeaderProfile,
  } = useTeamDraft()
  const navigate = useNavigate()

  const [loadingProfile, setLoadingProfile] = useState(true)
  const [memberErrors, setMemberErrors] = useState([])
  const [teamErrors, setTeamErrors] = useState([])
  const [termsError, setTermsError] = useState('')

  useEffect(() => {
    let active = true
    api
      .getStudentProfile()
      .then((profile) => {
        if (!active) return
        if (profile.has_submitted_team) {
          navigate('/status', { replace: true })
          return
        }
        if (!rulesAccepted) {
          navigate('/rules', { replace: true })
          return
        }
        applyLeaderProfile(profile)
      })
      .finally(() => {
        if (active) setLoadingProfile(false)
      })
    return () => {
      active = false
    }
  }, [applyLeaderProfile, navigate, rulesAccepted])

  const activeMembers = members.slice(0, teamSize)

  const handleTermsChange = (checked) => {
    setTermsAccepted(checked)
    setTermsError(checked ? '' : TERMS_REQUIRED_MESSAGE)
  }

  const handleReviewProceed = (e) => {
    e.preventDefault()
    if (!termsAccepted) {
      setTermsError(TERMS_REQUIRED_MESSAGE)
      return
    }
    const result = validateTeamDraft(activeMembers, teamSize)
    setMemberErrors(result.memberErrors)
    setTeamErrors(result.teamErrors)
    if (result.isValid && termsAccepted) {
      setTermsError('')
      navigate('/register/review')
    } else {
      window.scrollTo({ top: 0, behavior: 'smooth' })
    }
  }

  if (loadingProfile) {
    return <TeamMembersSkeleton />
  }

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6">
      <StepProgress current="members" />

      <form onSubmit={handleReviewProceed} className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#010D47] text-[#00FFFF]">
              <Users className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-[#010D47]">
                Team Member Registration
              </h1>
              <p className="text-xs text-slate-500">
                Students can form teams with any III CSE members across sections/groups, including at least 1 Male &amp; 1 Female.
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <label
              htmlFor="member-page-size"
              className="text-xs font-bold uppercase tracking-wide text-[#010D47]"
            >
              Team Size:
            </label>
            <select
              id="member-page-size"
              value={teamSize}
              onChange={(e) => {
                setTeamSize(Number(e.target.value))
                setMemberErrors([])
                setTeamErrors([])
              }}
              className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-semibold text-[#010D47] focus:border-[#010D47] focus:outline-none"
            >
              <option value={2}>2 Members</option>
              <option value={3}>3 Members</option>
              <option value={4}>4 Members</option>
            </select>
          </div>
        </div>

        {teamErrors.length > 0 && (
          <AlertBanner type="error" title="Please fix the following team issues:">
            <ul className="list-disc pl-5 space-y-1">
              {teamErrors.map((err) => (
                <li key={err}>{err}</li>
              ))}
            </ul>
          </AlertBanner>
        )}

        <div className="space-y-6">
          {activeMembers.map((member, idx) => (
            <StudentDetailFormCard
              key={idx}
              index={idx}
              member={member}
              allMembers={activeMembers}
              errors={memberErrors[idx] || {}}
              expectedGroup=""
              onChange={updateMember}
            />
          ))}
        </div>

        {/* Mandatory Terms & Conditions Acceptance before Review */}
        <section className="rounded-2xl border border-[#FF6600]/35 bg-white p-5 sm:p-6 shadow-xs space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3">
            <div className="flex items-center gap-2 text-[#010D47] font-bold text-sm sm:text-base">
              <FileCheck2 className="h-5 w-5 text-[#FF6600] shrink-0" />
              Terms &amp; Conditions Acceptance *
            </div>
            <Link
              to="/register/terms"
              className="text-xs font-bold text-[#010D47] hover:text-[#FF6600] underline"
            >
              Read Full Terms &amp; Conditions →
            </Link>
          </div>

          <label
            htmlFor="terms-accept-checkbox"
            className="flex items-start gap-3 rounded-xl border border-slate-200 bg-[#F5F7FC] p-4 cursor-pointer select-none"
          >
            <input
              id="terms-accept-checkbox"
              type="checkbox"
              checked={Boolean(termsAccepted)}
              onChange={(e) => handleTermsChange(e.target.checked)}
              className="mt-1 h-4 w-4 rounded border-slate-300 text-[#FF6600] focus:ring-[#FF6600] shrink-0 cursor-pointer"
            />
            <span className="text-sm font-medium text-[#010D47] leading-relaxed">
              {CONFIRMATION_STATEMENT}
            </span>
          </label>

          {(!termsAccepted || termsError) && (
            <div
              role="alert"
              className="flex items-center gap-2 rounded-xl border border-amber-300 bg-amber-50 px-4 py-2.5 text-xs sm:text-sm font-medium text-amber-900"
            >
              <AlertCircle className="h-4 w-4 text-[#FF6600] shrink-0" />
              <span>{termsError || TERMS_REQUIRED_MESSAGE}</span>
            </div>
          )}
        </section>

        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-5">
          <button
            type="button"
            onClick={() => navigate('/register/team-size')}
            className="btn-secondary"
          >
            <ArrowLeft className="h-4 w-4 text-[#00FFFF]" />
            Change Team Size
          </button>

          <div
            onClick={() => {
              if (!termsAccepted) setTermsError(TERMS_REQUIRED_MESSAGE)
            }}
          >
            <button
              type="submit"
              disabled={!termsAccepted}
              className="btn-primary py-3 px-6 disabled:bg-slate-300 disabled:text-slate-500 disabled:cursor-not-allowed"
            >
              Review Team Details
              <ArrowRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      </form>
    </div>
  )
}
