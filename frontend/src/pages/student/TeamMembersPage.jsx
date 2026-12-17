import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowLeft, ArrowRight, Users } from 'lucide-react'
import { api } from '../../services/api'
import { useTeamDraft } from '../../context/TeamDraftContext'
import { REG_NO_REGEX, formatCgpaDisplay, normalizeRegNo, validateTeamDraft } from '../../services/validation'
import StepProgress from '../../components/StepProgress'
import StudentDetailFormCard from '../../components/StudentDetailFormCard'
import DynamicTermsSection from '../../components/DynamicTermsSection'
import AlertBanner from '../../components/AlertBanner'
import { TeamMembersSkeleton } from '../../components/Skeletons'

export default function TeamMembersPage() {
  const {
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
      .then(async (profile) => {
        if (!active) return
        if (profile.has_submitted_team) {
          navigate('/status', { replace: true })
          return
        }
        applyLeaderProfile(profile)

        // Refresh already-entered teammate drafts from DB so updated Excel CGPAs appear automatically
        await Promise.all(
          members.slice(1, teamSize).map(async (m, offset) => {
            const idx = offset + 1
            const cleanReg = normalizeRegNo(m.registration_number)
            if (!REG_NO_REGEX.test(cleanReg)) return
            try {
              const res = await api.verifyTeamMember(cleanReg, null, null)
              if (!active || !res.valid) return
              updateMember(idx, {
                registration_number: res.registration_number,
                student_name: res.student_name || '',
                gender: res.preloaded_gender || '',
                section: res.preloaded_section || '',
                branch: res.preloaded_branch || 'CSE',
                year: res.preloaded_year || 'III Year',
                cgpa:
                  res.preloaded_cgpa !== null && res.preloaded_cgpa !== undefined
                    ? String(res.preloaded_cgpa)
                    : '',
                cgpa_display:
                  res.preloaded_cgpa_display || formatCgpaDisplay(res.preloaded_cgpa),
                verified: true,
                verifyError: '',
                lockedFields: {
                  student_name: true,
                  gender: true,
                  section: true,
                  branch: true,
                  year: true,
                  cgpa: true,
                },
              })
            } catch {
              // ignore transient refresh failure
            }
          })
        )
      })
      .finally(() => {
        if (active) setLoadingProfile(false)
      })
    return () => {
      active = false
    }
  }, [applyLeaderProfile, navigate]) // eslint-disable-line react-hooks/exhaustive-deps

  const activeMembers = members.slice(0, teamSize)

  const handleTermsChange = (checked) => {
    setTermsAccepted(checked)
    if (checked) {
      setTermsError('')
    }
  }

  const handleReviewProceed = (e) => {
    e.preventDefault()
    if (!termsAccepted) {
      setTermsError(
        'Please agree to the team development requirements and additional opportunity to continue.'
      )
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

      <form onSubmit={handleReviewProceed} autoComplete="off" className="space-y-6">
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
                Enter valid III CSE registration numbers to auto-fill student details across sections A1–A6, including at least 1 Male &amp; 1 Female member.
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
                setTermsError('')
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
              onChange={updateMember}
            />
          ))}
        </div>

        {/* Dynamic Team-Size-Based Terms & Conditions */}
        <DynamicTermsSection
          teamSize={teamSize}
          accepted={termsAccepted}
          onAcceptChange={handleTermsChange}
          showCheckbox
          error={termsError}
        />

        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white p-5">
          <button
            type="button"
            onClick={() => navigate('/register/team-size')}
            className="btn-secondary"
          >
            <ArrowLeft className="h-4 w-4 text-[#00FFFF]" />
            Change Team Size
          </button>

          <button
            type="submit"
            disabled={!termsAccepted}
            className="btn-primary py-3 px-6 disabled:bg-slate-300 disabled:text-slate-500 disabled:cursor-not-allowed"
          >
            Review Team Details
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>
      </form>
    </div>
  )
}
