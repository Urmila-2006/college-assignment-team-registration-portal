import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowLeft, ArrowRight, Crown, Users } from 'lucide-react'
import { api } from '../../services/api'
import { useTeamDraft } from '../../context/TeamDraftContext'
import StepProgress from '../../components/StepProgress'
import { TeamSizeSkeleton } from '../../components/Skeletons'
import AlertBanner from '../../components/AlertBanner'

export default function TeamSizePage() {
  const { teamSize, setTeamSize, members, applyLeaderProfile } = useTeamDraft()
  const navigate = useNavigate()
  const [loadingProfile, setLoadingProfile] = useState(true)
  const [error, setError] = useState('')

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
        applyLeaderProfile(profile)
      })
      .catch((err) => {
        if (active) setError(err.message || 'Unable to load your profile.')
      })
      .finally(() => {
        if (active) setLoadingProfile(false)
      })
    return () => {
      active = false
    }
  }, [applyLeaderProfile, navigate])

  if (loadingProfile) {
    return <TeamSizeSkeleton />
  }

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
      <StepProgress current="size" />

      <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8 space-y-6">
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-[#010D47] text-[#00FFFF]">
            <Users className="h-6 w-6" />
          </div>
          <div>
            <h1 className="text-2xl font-bold text-[#010D47]">
              Select Your Team Size
            </h1>
            <p className="text-sm text-slate-500">
              Choose 2, 3, or 4 members. Team Member 1 is automatically assigned
              as the Team Leader.
            </p>
          </div>
        </div>

        {error && <AlertBanner type="error">{error}</AlertBanner>}

        <div className="rounded-2xl border border-[#010D47]/15 bg-[#F5F7FC] p-5">
          <label
            htmlFor="team-size-select"
            className="block text-xs font-bold uppercase tracking-wide text-[#010D47] mb-2"
          >
            Number of Team Members
          </label>
          <select
            id="team-size-select"
            value={teamSize}
            onChange={(e) => setTeamSize(Number(e.target.value))}
            className="w-full max-w-xs rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-semibold text-[#010D47] focus:border-[#010D47] focus:outline-none focus:ring-2 focus:ring-[#00FFFF]/30"
          >
            <option value={2}>2 Members</option>
            <option value={3}>3 Members</option>
            <option value={4}>4 Members</option>
          </select>
        </div>

        <div>
          <h2 className="text-sm font-bold uppercase tracking-wide text-slate-500 mb-3">
            Generated Team Slots ({teamSize} Members)
          </h2>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {members.slice(0, teamSize).map((m, idx) => (
              <div
                key={idx}
                className={`rounded-xl border p-4 ${
                  idx === 0
                    ? 'border-[#010D47]/30 bg-[#010D47]/5'
                    : 'border-slate-200 bg-[#F5F7FC]'
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="text-sm font-bold text-[#010D47]">
                    Member {idx + 1}
                  </span>
                  {idx === 0 ? (
                    <span className="inline-flex items-center gap-1 rounded-full bg-[#010D47] border border-[#00FFFF]/40 px-2.5 py-0.5 text-[11px] font-bold uppercase tracking-wider text-[#00FFFF]">
                      <Crown className="h-3 w-3 text-[#FF6600]" />
                      TEAM LEADER
                    </span>
                  ) : (
                    <span className="rounded-full bg-slate-200 px-2.5 py-0.5 text-[11px] font-semibold text-slate-700">
                      To Be Filled
                    </span>
                  )}
                </div>
                {idx === 0 ? (
                  <p className="mt-1.5 text-xs text-[#010D47] font-medium">
                    {m.student_name} ({m.registration_number})
                    {m.section ? ` • Section ${m.section}` : ''}
                  </p>
                ) : (
                  <p className="mt-1.5 text-xs text-slate-500">
                    Enter verified student details in the next step.
                  </p>
                )}
              </div>
            ))}
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-200">
          <button
            type="button"
            onClick={() => navigate('/rules')}
            className="btn-secondary"
          >
            <ArrowLeft className="h-4 w-4 text-[#00FFFF]" />
            Back to Rules
          </button>

          <button
            type="button"
            onClick={() => navigate('/register/members')}
            className="btn-primary px-6"
          >
            Fill Member Details
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  )
}
