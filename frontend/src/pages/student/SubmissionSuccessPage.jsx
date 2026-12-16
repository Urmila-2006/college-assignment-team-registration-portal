import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Award, CheckCircle2, Lock, ArrowRight } from 'lucide-react'
import { api } from '../../services/api'
import { useTeamDraft } from '../../context/TeamDraftContext'
import StepProgress from '../../components/StepProgress'
import { SubmissionSuccessSkeleton } from '../../components/Skeletons'
import AlertBanner from '../../components/AlertBanner'

export default function SubmissionSuccessPage() {
  const { submittedTeam, setSubmittedTeam } = useTeamDraft()
  const [team, setTeam] = useState(submittedTeam)
  const [loading, setLoading] = useState(!submittedTeam)
  const [error, setError] = useState('')

  useEffect(() => {
    if (submittedTeam) return
    api
      .getMyTeam()
      .then((data) => {
        setTeam(data)
        setSubmittedTeam(data)
      })
      .catch((err) => setError(err.message || 'Unable to load submitted team.'))
      .finally(() => setLoading(false))
  }, [submittedTeam, setSubmittedTeam])

  if (loading) return <SubmissionSuccessSkeleton />
  if (error) return <div className="mx-auto max-w-3xl p-6"><AlertBanner type="error">{error}</AlertBanner></div>
  if (!team) return null

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
      <StepProgress current="success" />

      <div className="rounded-3xl border border-slate-200 bg-white shadow-lg overflow-hidden">
        <div className="bg-[#010D47] px-6 py-8 text-white text-center border-b border-[#00FFFF]/30">
          <div className="mx-auto mb-3 flex h-14 w-14 items-center justify-center rounded-full bg-white/10 border border-[#00FFFF]/40">
            <CheckCircle2 className="h-9 w-9 text-[#00FFFF]" />
          </div>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-white">
            Team Successfully Registered!
          </h1>
          <p className="mt-2 text-sm text-slate-200">
            Your team details have been verified, saved to PostgreSQL, and
            permanently locked.
          </p>
        </div>

        <div className="p-6 sm:p-8 space-y-6">
          <div className="flex flex-col items-center justify-center rounded-2xl border border-[#010D47]/20 bg-[#F5F7FC] p-6 text-center">
            <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-[#FF6600]">
              <Award className="h-4 w-4" />
              Assigned Batch Number
            </span>
            <p className="mt-1 text-4xl font-black tracking-tight text-[#010D47]">
              {team.team_number}
            </p>
            <p className="mt-2 text-xs font-semibold text-slate-600">
              {team.team_size} Members • Sections:{' '}
              {[...new Set((team.members || []).map((m) => m.section))].join(', ')} • Leader:{' '}
              {team.leader_name} ({team.leader_registration_number})
            </p>
          </div>

          <div className="flex items-center gap-3 rounded-xl border border-slate-200 bg-[#F5F7FC] p-4 text-xs sm:text-sm text-[#010D47]">
            <Lock className="h-5 w-5 text-[#010D47] shrink-0" />
            <span>
              This team registration is locked and cannot be edited by students.
              Submitted on {new Date(team.submitted_at).toLocaleString()}.
            </span>
          </div>

          <div className="flex justify-center">
            <Link to="/status" className="btn-primary py-3 px-6">
              View Full Team Registration Status
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>
      </div>
    </div>
  )
}
